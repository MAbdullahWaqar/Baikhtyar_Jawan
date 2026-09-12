import os
import json
from unified_rag import UnifiedRAG

def main():
    rag = UnifiedRAG()
    current_count = rag.count()
    print(f"Current ChromaDB document count: {current_count}")

    # 1. Load BTEC chunks (398 items)
    btec_file = os.path.join(os.path.dirname(__file__), "10_BTEC_Curriculum_Chunks.json")
    if os.path.exists(btec_file):
        with open(btec_file, "r", encoding="utf-8") as f:
            btec_chunks = json.load(f)
        print(f"Loaded {len(btec_chunks)} BTEC chunks.")
        rag.add_chunks(btec_chunks, batch_size=64)

    # 2. Load English Unstructured (5,893 items)
    cleaned_dir = "/Users/muhammadabdullahwaqar/Documents/Projects/FYP/Datasets/Cleaned_Dataset_FYP"
    eng_unstr_file = os.path.join(cleaned_dir, "04_Unstructured_English.json")
    if os.path.exists(eng_unstr_file):
        with open(eng_unstr_file, "r", encoding="utf-8") as f:
            eng_unstr = json.load(f)
        print(f"Loaded {len(eng_unstr)} English unstructured textbook chunks.")
        # Add first 1500 key chunks for fast prototype indexing
        rag.add_chunks(eng_unstr[:1500], batch_size=128)

    print(f"\nFinal ChromaDB collection count: {rag.count()}")

    # Test retrieval
    query = "How to test alternator charging voltage and diagnostic steps"
    print(f"\nTesting retrieval for: '{query}'")
    results = rag.retrieve(query, top_k=3)
    for i, r in enumerate(results, 1):
        print(f"\n--- Result {i} (Source: {r['metadata'].get('source')}, Topic: {r['metadata'].get('topic')}) ---")
        print(r['text'][:250] + "...")

if __name__ == "__main__":
    main()
