import os
from pathlib import Path
import re
import chromadb
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer
import torch

load_dotenv()

SOP_PATH = Path("data/sop_kualitas_udara_ruang_kelas.md")
CHROMA_DIR = Path("chroma_db")
COLLECTION_NAME = "sop_kualitas_udara_kelas"
DEFAULT_EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "google/embeddinggemma-2")


def chunk_markdown_hierarchical(md_text: str, source_name: str, max_words: int = 180) -> list[dict]:
    """Memecah dokumen Markdown per subbab sambil mempertahankan jejak heading induk."""
    lines = md_text.strip().splitlines()
    h1, h2 = "", ""
    sections: list[tuple[str, str]] = []
    buf: list[str] = []

    def flush() -> None:
        text = "\n".join(buf).strip()
        if text:
            headings = " > ".join(h for h in (h1, h2) if h)
            sections.append((headings, text))

    for line in lines:
        if line.startswith("# "):
            flush()
            buf = []
            h1, h2 = line[2:].strip(), ""
        elif line.startswith("## "):
            flush()
            buf = []
            h2 = line[3:].strip()
        else:
            buf.append(line)
    flush()

    chunks: list[dict] = []
    idx = 0
    for headings, text in sections:
        words = text.split()
        if len(words) <= max_words:
            chunks.append(
                {
                    "chunk_id": f"chunk_{idx}",
                    "source": source_name,
                    "headings": headings,
                    "text": text,
                }
            )
            idx += 1
        else:
            paragraphs = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
            curr: list[str] = []
            curr_len = 0
            for p in paragraphs:
                p_len = len(p.split())
                if curr and curr_len + p_len > max_words:
                    chunks.append(
                        {
                            "chunk_id": f"chunk_{idx}",
                            "source": source_name,
                            "headings": headings,
                            "text": "\n".join(curr),
                        }
                    )
                    idx += 1
                    curr, curr_len = [p], p_len
                else:
                    curr.append(p)
                    curr_len += p_len
            if curr:
                chunks.append(
                    {
                        "chunk_id": f"chunk_{idx}",
                        "source": source_name,
                        "headings": headings,
                        "text": "\n".join(curr),
                    }
                )
                idx += 1
    return chunks


class AirQualityRAG:
    """Kelas VectorStore dan Retriever RAG sesuai konvensi OOP Bab 2 dan Bab 5."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        chroma_dir: Path = CHROMA_DIR,
    ) -> None:
        self.model_name = model_name
        self.chroma_dir = Path(chroma_dir)
        self.model = self._load_embedding_model(model_name)
        self.client = chromadb.PersistentClient(path=str(self.chroma_dir))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )

    @staticmethod
    def _load_embedding_model(model_name: str) -> SentenceTransformer:
        lower = model_name.lower()
        if "embeddinggemma-2" in lower:
            # Wajib float32 di CPU (atau bfloat16 di GPU didukung); dilarang float16 (mencegah NaN)
            dtype = torch.bfloat16 if (torch.cuda.is_available() and torch.cuda.is_bf16_supported()) else torch.float32
            return SentenceTransformer(
                model_name,
                model_kwargs={"dtype": dtype},
                config_kwargs={"vision_config": None, "audio_config": None},
            )
        return SentenceTransformer(model_name)

    def _format_doc(self, headings: str, text: str) -> str:
        lower = self.model_name.lower()
        if "embeddinggemma-2" in lower:
            title = headings.strip() if headings.strip() else "none"
            return f"title: {title} | text: {text.strip()}"
        if "e5" in lower:
            return f"passage: {headings}. {text.strip()}"
        return f"{headings}\n{text.strip()}"

    def _format_query(self, query: str) -> str:
        lower = self.model_name.lower()
        if "embeddinggemma-2" in lower:
            return f"task: search result | query: {query.strip()}"
        if "e5" in lower:
            return f"query: {query.strip()}"
        return query.strip()

    def ingest_markdown(self, file_path: Path = SOP_PATH) -> int:
        if not file_path.exists():
            raise FileNotFoundError(f"Dokumen SOP tidak ditemukan: {file_path}")
        raw_text = file_path.read_text(encoding="utf-8")
        chunks = chunk_markdown_hierarchical(raw_text, source_name=file_path.name, max_words=180)

        ids = [c["chunk_id"] for c in chunks]
        documents = [c["text"] for c in chunks]
        metadatas = [
            {
                "chunk_id": c["chunk_id"],
                "source": c["source"],
                "headings": c["headings"],  # String skalar datar aman untuk ChromaDB 1.x
            }
            for c in chunks
        ]
        texts_to_embed = [self._format_doc(c["headings"], c["text"]) for c in chunks]

        embeddings = self.model.encode(
            texts_to_embed,
            batch_size=16,
            normalize_embeddings=True,
            show_progress_bar=True,
        ).tolist()

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        return len(chunks)

    def search_docs(self, query: str, top_k: int = 3) -> dict:
        """Mencari potongan SOP paling relevan menggunakan Cosine Similarity."""
        if self.collection.count() == 0:
            return {
                "found": False,
                "message": "Basis pengetahuan SOP masih kosong. Jalankan 'uv run python ingest_rag.py' terlebih dahulu.",
                "results": [],
            }

        k = max(1, min(int(top_k), self.collection.count()))
        query_vec = self.model.encode(
            [self._format_query(query)],
            normalize_embeddings=True,
        ).tolist()

        raw = self.collection.query(
            query_embeddings=query_vec,
            n_results=k,
            include=["documents", "metadatas", "distances"],
        )

        items = []
        for doc, meta, dist in zip(raw["documents"][0], raw["metadatas"][0], raw["distances"][0]):
            similarity = round(1.0 - float(dist), 4)
            items.append(
                {
                    "chunk_id": meta["chunk_id"],
                    "source": meta["source"],
                    "headings": meta["headings"],
                    "similarity": similarity,
                    "text": doc,
                }
            )

        return {
            "found": bool(items),
            "query": query,
            "embedding_model": self.model_name,
            "results": items,
        }