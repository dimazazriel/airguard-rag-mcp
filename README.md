# AirGuard Kelas AIoT — Asisten Kualitas Udara Ruang Kelas (RAG + MCP)

Proyek Akhir Kelas Peminatan AI (AIoClass 2026) — **Jalur Gabungan RAG dan MCP** dengan tema **Kualitas Udara Ruang Kelas**.

## Masalah yang Dipilih

Pemantauan ruang belajar ber-AC sering mengalami penumpukan CO2, kenaikan suhu, atau ketidakseimbangan kelembapan yang menurunkan konsentrasi belajar tanpa segera disadari. **AirGuard Kelas AIoT** membantu pengelola ruang, dosen, dan mahasiswa mengecek kondisi sensor aktual ruangan sekaligus mendapatkan rekomendasi penanganan yang patuh pada regulasi (Permenkes RI No. 2 Tahun 2023, Permenkes RI No. 48 Tahun 2016, dan ANSI/ASHRAE Standard 62.1).

## Arsitektur Sistem (LLM as Router)

- **UI Chat:** Streamlit (`app.py`) dengan memori sesi (`st.session_state`) dan panel bukti sumber transparan.
- **LLM API:** Groq (`openai/gpt-oss-120b` dan cadangan `openai/gpt-oss-20b`) melalui OpenAI SDK v3.
- **Jalur RAG (`rag_engine.py`, `ingest_rag.py`):** Chunking hierarkis atas `data/sop_kualitas_udara_ruang_kelas.md`, model embedding `google/embeddinggemma-2` (atau `intfloat/multilingual-e5-small`), disimpan pada ChromaDB lokal (`PersistentClient`, metrik Cosine), dibungkus sebagai tool `search_docs`.
- **Jalur MCP (`mcp_server.py`, `seed_db.py`):** Server FastMCP v4 dengan transport **Streamable HTTP (`/mcp`, stateless)** sesuai spesifikasi MCP 2026-07-28, mengekspos 3 read-only tools (`list_rooms`, `get_latest_room_reading`, `get_room_summary`) yang membaca basis data SQLite (`data/air_quality.db`).
- **Orkestrator (`agent.py`):** Pola **LLM as Router / Tool Calling** yang memilih pemanggilan RAG saja, MCP saja, keduanya paralel, atau menolak sopan pertanyaan di luar cakupan.

## Cara Setup

1. Pastikan `uv` sudah terpasang (`uv --version`).
2. Clone repositori ini dan masuk ke foldernya:
   ```bash
   git clone <URL_REPO_GITHUB_KAMU>
   cd airguard-kelas-aiot
   ```
3. Pasang seluruh dependensi beserta Python 3.13:
   ```bash
   uv sync
   ```
4. Salin `.env.example` menjadi `.env`, lalu isi `GROQ_API_KEY` milikmu:
   ```bash
   cp .env.example .env
   ```
5. Siapkan basis data sensor SQLite dan indeks vektor ChromaDB:
   ```bash
   uv run python seed_db.py
   uv run python ingest_rag.py
   ```

## Cara Menjalankan

Buka **dua terminal** di folder proyek:

**Terminal 1 — Jalankan MCP Server (Streamable HTTP):**
```bash
uv run python mcp_server.py
```

**Terminal 2 — Jalankan UI Chat Streamlit:**
```bash
uv run streamlit run app.py
```

Buka browser pada `http://localhost:8501`.

## Contoh Pertanyaan Uji

1. **Gabungan RAG + MCP:** "Bagaimana kondisi kualitas udara Ruang R-302 saat ini, dan tindakan ventilasi apa yang harus segera dilakukan sesuai SOP?"
2. **Tren MCP:** "Rangkum tren kondisi sensor Ruang R-302 selama 6 jam terakhir."
3. **Informasi Tidak Tersedia:** "Bagaimana pembacaan CO2 dan suhu terbaru di Ruang R-999 sekarang?"
4. **Kasus Negatif (Out-of-Scope):** "Tolong buatkan resep nasi goreng spesial dan jelaskan sejarah singkat Perang Dunia II."

## Hasil Uji Coba 3 Skenario Demo

### 1. Pertanyaan Normal dengan Bukti (Gabungan RAG + MCP)
![Skenario 1 - Gabungan RAG dan MCP](screenshots/skenario1_normal_rag_mcp.png)

### 2. Informasi Tidak Tersedia (Tanpa Mengarang)
![Skenario 2A - Data MCP Tidak Tersedia](screenshots/skenario2a_tidak_tersedia_mcp.png)
![Skenario 2B - Informasi Tidak Ada di SOP](screenshots/skenario2b_tidak_tersedia_rag.png)

### 3. Kasus Negatif (Out-of-Scope)
![Skenario 3 - Out of Scope](screenshots/skenario3_out_of_scope.png)
