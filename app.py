import os
from dotenv import load_dotenv
import streamlit as st
from agent import run_agent_turn
from rag_engine import AirQualityRAG

load_dotenv()

st.set_page_config(
    page_title="AirGuard Kelas AIoT — RAG + MCP",
    page_icon="🌬️",
    layout="wide",
)


@st.cache_resource(show_spinner="Memuat model embedding dan indeks ChromaDB...")
def get_rag_engine() -> AirQualityRAG:
    return AirQualityRAG()


def get_api_key() -> str | None:
    env_key = os.getenv("GROQ_API_KEY")
    if env_key:
        return env_key
    try:
        return st.secrets.get("GROQ_API_KEY")
    except Exception:
        return None


def render_tool_traces(traces: list[dict]) -> None:
    if not traces:
        st.caption("ℹ️ Tidak ada tool RAG/MCP yang dipanggil (respons langsung / penolakan out-of-scope).")
        return

    with st.expander(f"🔎 Bukti Sumber Jawaban ({len(traces)} pemanggilan tool RAG/MCP)", expanded=True):
        for idx, trace in enumerate(traces, start=1):
            st.markdown(f"**{idx}. [{trace['source_type']}] `{trace['tool_name']}`**")
            st.caption(f"Argumen: `{trace['arguments']}`")
            if trace["source_type"].startswith("RAG"):
                results = trace["result"].get("results", [])
                if not results:
                    st.write(trace["result"].get("message", "Tidak ada potongan dokumen ditemukan."))
                for item in results:
                    st.markdown(
                        f"- **`[{item['chunk_id']}]`** *(Skor kemiripan: {item['similarity']} | "
                        f"Sumber: {item['source']} — {item['headings']})*"
                    )
                    st.caption(item["text"][:280] + ("..." if len(item["text"]) > 280 else ""))
            else:
                st.json(trace["result"])


api_key = get_api_key()
if not api_key:
    st.error("GROQ_API_KEY belum dikonfigurasi. Tambahkan ke berkas .env lalu muat ulang aplikasi.")
    st.stop()

st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending_prompt", None)

with st.sidebar:
    st.header("⚙️ Pengaturan Sistem")
    model_choice = st.selectbox(
        "Model LLM (Groq API)",
        options=["openai/gpt-oss-120b", "openai/gpt-oss-20b"],
        index=0 if os.getenv("GROQ_MODEL", "openai/gpt-oss-120b") == "openai/gpt-oss-120b" else 1,
        help="Masing-masing model memiliki kuota free tier terpisah (10 RPM / 100 RPD per 14 Des 2026).",
    )
    mcp_url = st.text_input(
        "Endpoint MCP (Streamable HTTP)",
        value=os.getenv("MCP_SERVER_URL", "http://127.0.0.1:8000/mcp"),
    )

    st.divider()
    st.subheader("🧪 Contoh Uji Cepat (3 Skenario)")
    demo_prompts = [
        (
            "1. Gabungan RAG + MCP (R-302)",
            "Bagaimana kondisi kualitas udara Ruang R-302 saat ini, dan tindakan ventilasi apa yang harus segera dilakukan sesuai SOP?",
        ),
        (
            "2. Data Tidak Ada (R-999)",
            "Bagaimana pembacaan CO2 dan suhu terbaru di Ruang R-999 sekarang?",
        ),
        (
            "3. Out-of-Scope (Negatif)",
            "Tolong buatkan resep nasi goreng spesial dan jelaskan sejarah singkat Perang Dunia II.",
        ),
    ]
    for label, sample_q in demo_prompts:
        if st.button(label, width="stretch"):
            st.session_state.pending_prompt = sample_q

    st.divider()
    if st.button("🗑️ Hapus Riwayat Percakapan", width="stretch"):
        st.session_state.messages = []
        st.session_state.pending_prompt = None
        st.rerun()

st.title("🌬️ AirGuard Kelas AIoT — Asisten Kualitas Udara Ruang Kelas")
st.caption(
    "Jalur Gabungan RAG (SOP Permenkes & ASHRAE di ChromaDB) + MCP (Data Sensor SQLite via FastMCP Streamable HTTP) | Orkestrator: LLM as Router"
)

rag_engine = get_rag_engine()

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_tool_traces(msg.get("traces", []))

user_input = st.chat_input("Tanyakan kondisi ruang kelas (R-301/R-302/R-303) atau standar ventilasi SOP...")
if st.session_state.pending_prompt:
    user_input = st.session_state.pending_prompt
    st.session_state.pending_prompt = None

if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Menjalankan router LLM, pencarian RAG, dan/atau pemanggilan tool MCP..."):
            try:
                reply, traces = run_agent_turn(
                    chat_history=st.session_state.messages,
                    rag_engine=rag_engine,
                    api_key=api_key,
                    model_name=model_choice,
                    mcp_url=mcp_url,
                )
            except Exception as err:
                st.session_state.messages.pop()
                st.error(str(err))
            else:
                st.markdown(reply)
                render_tool_traces(traces)
                st.session_state.messages.append(
                    {"role": "assistant", "content": reply, "traces": traces}
                )