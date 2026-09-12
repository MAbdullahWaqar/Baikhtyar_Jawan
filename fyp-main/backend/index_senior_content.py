import os
import json
from unified_rag import UnifiedRAG

def main():
    rag = UnifiedRAG()
    initial_count = rag.count()
    print(f"Current ChromaDB count before senior ingestion: {initial_count}")

    senior_file = "/Users/muhammadabdullahwaqar/Documents/Projects/FYP/Datasets/Cleaned_Dataset_FYP/07_Senior_Bloom_QA.json"
    if not os.path.exists(senior_file):
        print(f"Error: {senior_file} not found!")
        return

    with open(senior_file, "r", encoding="utf-8") as f:
        senior_qas = json.load(f)

    print(f"Loaded {len(senior_qas)} Senior Bloom QAs.")
    # Index 2000 diverse items across topics
    sample_items = senior_qas[:2000]
    
    formatted_chunks = []
    for idx, it in enumerate(sample_items):
        q = it.get("question", "").strip()
        a = it.get("answer", "").strip()
        topic = it.get("topic", "Auto Electrician")
        diff = it.get("difficulty", "Easy")
        dim = it.get("knowledge_dimension", "Conceptual")
        
        text = f"Question: {q}\nAnswer: {a}\nDifficulty: {diff} | Dimension: {dim}"
        formatted_chunks.append({
            "id": f"senior_bloom_{idx}",
            "text": text,
            "topic": topic,
            "source": "Senior-Bloom-QA-NAVTTC",
            "language": it.get("language", "en"),
            "level": "Beginner" if diff.lower() == "easy" else ("Intermediate" if diff.lower() in ["medium", "intermediate"] else "Advanced")
        })

    rag.add_chunks(formatted_chunks, batch_size=128)
    final_count = rag.count()
    print(f"Ingestion complete! New ChromaDB total: {final_count} documents.")

if __name__ == "__main__":
    main()
