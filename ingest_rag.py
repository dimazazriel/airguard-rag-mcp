from rag_engine import AirQualityRAG, SOP_PATH


def main() -> None:
    print("Memuat model embedding dan mengindeks dokumen SOP...")
    rag = AirQualityRAG()
    total = rag.ingest_markdown(SOP_PATH)
    print(f"Ingestion selesai! Tersimpan {total} chunks dari {SOP_PATH.name} ke folder chroma_db/.")

    print("\nUji cepat pencarian RAG (sanity check):")
    sample = rag.search_docs("Berapa batas aman CO2 ruang kelas dan langkah ventilasi darurat?", top_k=2)
    for item in sample["results"]:
        print(f"- [{item['chunk_id']}] skor={item['similarity']} | bagian='{item['headings']}'")


if __name__ == "__main__":
    main()