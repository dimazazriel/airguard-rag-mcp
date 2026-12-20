import asyncio
import concurrent.futures
import json
from typing import Any
from dotenv import load_dotenv
from fastmcp import Client
from openai import APIError, AuthenticationError, BadRequestError, OpenAI, RateLimitError
from rag_engine import AirQualityRAG

load_dotenv()

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MAX_TOOL_ITERATIONS = 5
HISTORY_WINDOW_MESSAGES = 6  # Maks 3 giliran terakhir agar hemat batas 8.000 TPM Groq

SYSTEM_PROMPT = """Kamu adalah AirGuard, Asisten AI Pemantau Kualitas Udara Ruang Kelas Gedung FIK Lantai 3 (KSM AIoT Kampus).

PERAN DAN BATASAN KETAT:
1. Ruang lingkupmu adalah segala hal yang berkaitan dengan kualitas udara ruang kelas (suhu, kelembapan, CO2, PM2.5), kondisi & sensor ruangan (R-301, R-302, R-303, SCD40, DHT22), fasilitas ventilasi/AC kelas, serta seluruh isi dokumen SOP kualitas udara ruang kelas.
2. KASUS OUT-OF-SCOPE (Skenario Negatif): HANYA jika pertanyaan benar-benar berada di luar topik ruang kelas/sensor/SOP (misalnya resep masakan, sejarah, koding umum, politik, olahraga, atau hiburan), JANGAN memanggil tool apa pun. Tolak dengan sopan dalam 2-3 kalimat dan jelaskan batasan peranmu.
3. PEMILIHAN TOOL (LLM AS ROUTER — WAJIB VERIFIKASI):
   - WAJIB panggil `search_docs` terlebih dahulu untuk SETIAP pertanyaan yang menanyakan isi dokumen SOP/panduan, standar baku mutu, ventilasi/AC, atau hal terkait sensor/ruang kelas—meskipun kamu menduga informasinya mungkin tidak tercantum di dokumen. Jangan pernah menyimpulkan isi SOP tanpa memanggil `search_docs` dulu.
   - WAJIB panggil `list_rooms`, `get_latest_room_reading`, atau `get_room_summary` jika pertanyaan meminta daftar ruangan, angka sensor terbaru, atau statistik tren ruangan tertentu (termasuk jika kode ruangannya belum kamu kenal, untuk memverifikasi langsung ke basis data).
   - Jika pertanyaan menanyakan kondisi ruangan SEKALIGUS rekomendasi/analisis sesuai SOP, panggil tool MCP dan `search_docs` secara bersamaan.
4. KEJUJURAN FAKTUAL & ANTI-HALUSINASI (SETELAH MEMANGGIL TOOL):
   - Semua angka sensor dan aturan WAJIB berasal persis dari keluaran tool. Dilarang keras mengarang angka, nama ruangan, biaya, jadwal, atau aturan baru.
   - Jika tool MCP mengembalikan `found: false`, katakan dengan jujur bahwa data ruangan tersebut tidak tersedia di basis data dan sebutkan daftar ruangan yang tersedia jika ada.
   - Jika setelah memanggil `search_docs`, potongan dokumen yang dikembalikan tidak memuat jawaban yang ditanyakan, nyatakan dengan jelas: "Informasi tersebut tidak ditemukan dalam dokumen SOP kualitas udara yang tersedia."
5. SITASI WAJIB:
   - Setiap fakta yang diambil dari dokumen SOP (`search_docs`) WAJIB menyertakan sitasi persis berupa `[chunk_id]` dan menyebutkan nama bagian/subbabnya, contoh: `[chunk_2]` (Bagian 3. Ambang Batas CO2).
   - Jangan pernah mengubah atau mengarang `chunk_id`.
   - Untuk angka dari tool MCP, sebutkan kode ruangan dan waktu pencatatan (`recorded_at` atau rentang `window_start` - `window_end`).
6. Jawab ringkas, terstruktur, dan jelas dalam Bahasa Indonesia (kecuali pengguna sengaja bertanya dalam Bahasa Inggris, maka jawab dalam Bahasa Inggris dengan sitasi tetap utuh)."""

RAG_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "search_docs",
        "description": (
            "Mencari dan memverifikasi isi dokumen SOP Kualitas Udara Ruang Kelas "
            "(termasuk baku mutu suhu, kelembapan, PM2.5, CO2, ventilasi/AC, perawatan sensor SCD40/DHT22, "
            "atau mengecek apakah suatu aturan, biaya, harga, atau jadwal tercantum di dalam dokumen SOP)."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Kueri pencarian semantik dalam Bahasa Indonesia atau Inggris.",
                },
                "top_k": {
                    "type": "integer",
                    "description": "Jumlah potongan dokumen teratas yang diambil (default 3, maks 5).",
                    "default": 3,
                },
            },
            "required": ["query"],
        },
    },
}

def _mcp_tools_to_openai_schema(mcp_tools: list[Any]) -> list[dict]:
    converted = []
    for tool in mcp_tools:
        schema = getattr(tool, "inputSchema", None) or {"type": "object", "properties": {}}
        converted.append(
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": schema,
                },
            }
        )
    return converted


def _extract_mcp_result(call_result: Any) -> Any:
    if getattr(call_result, "data", None) is not None:
        return call_result.data
    if getattr(call_result, "structured_content", None) is not None:
        return call_result.structured_content
    content_blocks = getattr(call_result, "content", None)
    if content_blocks:
        texts = [getattr(block, "text", str(block)) for block in content_blocks]
        joined = "\n".join(texts).strip()
        try:
            return json.loads(joined)
        except json.JSONDecodeError:
            return {"raw_text": joined}
    return {"message": "Tool MCP tidak mengembalikan konten."}


async def _run_agent_turn_async(
    chat_history: list[dict],
    rag_engine: AirQualityRAG,
    api_key: str,
    model_name: str,
    mcp_url: str,
) -> tuple[str, list[dict]]:
    llm = OpenAI(api_key=api_key, base_url=GROQ_BASE_URL)
    tool_traces: list[dict] = []

    recent_history = [
        {"role": m["role"], "content": m["content"]}
        for m in chat_history[-HISTORY_WINDOW_MESSAGES:]
        if m.get("role") in ("user", "assistant")
    ]
    working_msgs: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}] + recent_history

    try:
        async with Client(mcp_url) as mcp_client:
            # Fase 1: MCP Discovery
            discovered_mcp_tools = await mcp_client.list_tools()
            mcp_tool_names = {t.name for t in discovered_mcp_tools}
            all_tools = [RAG_TOOL_SCHEMA] + _mcp_tools_to_openai_schema(discovered_mcp_tools)

            # Fase 2: Multi-turn Execution (LLM as Router)
            for _ in range(MAX_TOOL_ITERATIONS):
                resp = llm.chat.completions.create(
                    model=model_name,
                    messages=working_msgs,
                    tools=all_tools,
                    tool_choice="auto",
                    temperature=0.1,
                    max_completion_tokens=1536,
                    reasoning_effort="low",
                )
                assistant_msg = resp.choices[0].message

                if not assistant_msg.tool_calls:
                    final_text = (assistant_msg.content or "").strip()
                    if not final_text:
                        final_text = (
                            "Maaf, model kehabisan anggaran token penalaran sebelum mencetak jawaban akhir. "
                            "Silakan coba kirim ulang pertanyaan dengan kalimat lebih ringkas."
                        )
                    return final_text, tool_traces

                working_msgs.append(
                    {
                        "role": "assistant",
                        "content": assistant_msg.content or "",
                        "tool_calls": [tc.model_dump(exclude_none=True) for tc in assistant_msg.tool_calls],
                    }
                )

                for tc in assistant_msg.tool_calls:
                    tool_name = tc.function.name
                    try:
                        args = json.loads(tc.function.arguments or "{}")
                    except json.JSONDecodeError:
                        args = {}

                    if tool_name == "search_docs":
                        source_type = "RAG (ChromaDB)"
                        result_obj = rag_engine.search_docs(
                            query=str(args.get("query", "")),
                            top_k=int(args.get("top_k", 3)),
                        )
                    elif tool_name in mcp_tool_names:
                        source_type = "MCP (SQLite)"
                        try:
                            mcp_res = await mcp_client.call_tool(tool_name, args, raise_on_error=False)
                            result_obj = _extract_mcp_result(mcp_res)
                        except Exception as tool_err:
                            result_obj = {"found": False, "message": f"Gagal memanggil tool MCP: {tool_err}"}
                    else:
                        source_type = "Unknown"
                        result_obj = {"found": False, "message": f"Tool '{tool_name}' tidak dikenali."}

                    tool_traces.append(
                        {
                            "source_type": source_type,
                            "tool_name": tool_name,
                            "arguments": args,
                            "result": result_obj,
                        }
                    )

                    working_msgs.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "name": tool_name,
                            "content": json.dumps(result_obj, ensure_ascii=False),
                        }
                    )

            return (
                "Maaf, batas iterasi pemanggilan tool tercapai sebelum jawaban final tersusun.",
                tool_traces,
            )

    except AuthenticationError:
        raise RuntimeError("Autentikasi Groq gagal (HTTP 401). Periksa kembali nilai GROQ_API_KEY di berkas .env.")
    except RateLimitError as err:
        raise RuntimeError(
            "Batas kuota Groq Free Tier tercapai (HTTP 429: 10 RPM / 100 RPD / 8.000 TPM). "
            "Tunggu 30-60 detik, hapus riwayat chat, atau ganti model ke 'openai/gpt-oss-20b' di sidebar. "
            f"Detail: {err}"
        )
    except BadRequestError as err:
        raise RuntimeError(
            "Permintaan ditolak Groq (HTTP 400 — kadang terjadi jika format pemanggilan tool dari model meleset). "
            f"Coba kirim ulang pertanyaan atau klik Hapus Riwayat Percakapan. Detail: {err}"
        )
    except APIError as err:
        raise RuntimeError(f"Permintaan ke Groq API gagal: {err}")
    except Exception as err:
        raise RuntimeError(
            f"Terjadi galat saat menjalankan alur RAG/MCP (pastikan Terminal 1 menjalankan "
            f"'uv run python mcp_server.py' di {mcp_url}). Detail: {err}"
        )


def run_agent_turn(
    chat_history: list[dict],
    rag_engine: AirQualityRAG,
    api_key: str,
    model_name: str,
    mcp_url: str,
) -> tuple[str, list[dict]]:
    """Pembungkus sinkron aman untuk menjalankan coroutine FastMCP di dalam thread Streamlit."""
    coro = _run_agent_turn_async(chat_history, rag_engine, api_key, model_name, mcp_url)
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()