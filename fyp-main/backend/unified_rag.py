import os
import json
import chromadb
from chromadb.config import Settings
from pathlib import Path
from baikhtyar_memory.embeddings import LocalEmbeddings
from typing import List, Dict, Any, Optional

CHROMA_DIR = os.getenv("BJ_RAG_DIRECTORY", os.path.join(os.path.dirname(__file__), "data", "chroma_db"))
COLLECTION_NAME = "auto_electrician_kb"
EMBED_MODEL_NAME = "all-MiniLM-L6-v2"

class UnifiedRAG:
    def __init__(self, persist_dir: str = CHROMA_DIR):
        self.persist_dir = persist_dir
        os.makedirs(self.persist_dir, exist_ok=True)
        self.client = chromadb.PersistentClient(path=self.persist_dir)
        # Reuse verified CPU MiniLM files; no second GPU model or startup download.
        self.embed_model = LocalEmbeddings(Path(os.environ["BJ_MEMORY_EMBEDDING_CACHE"]))
        self.collection = self.client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"description": "Auto Electrician Multi-source Knowledge Base (BTEC + NAVTTC + Curated Datasets)"}
        )

    def count(self) -> int:
        return self.collection.count()

    def add_chunks(self, chunks: List[Dict[str, Any]], batch_size: int = 128):
        """Index chunks with documents, embeddings, and metadata."""
        total = len(chunks)
        print(f"Indexing {total} items into ChromaDB...")
        
        for i in range(0, total, batch_size):
            batch = chunks[i:i + batch_size]
            texts = []
            metadatas = []
            ids = []

            for idx, item in enumerate(batch):
                doc_id = item.get("id") or f"doc_{i + idx}_{item.get('source', 'curriculum')[:15]}"
                # Extract text content
                text = item.get("chunk_data") or item.get("text") or ""
                if not text and "question" in item:
                    text = f"Question: {item.get('question', '')}\nAnswer: {item.get('answer', '')}"
                
                if not text.strip():
                    continue

                texts.append(text)
                ids.append(str(doc_id))

                # Build clean metadata
                meta = {
                    "source": str(item.get("source", "BTEC")),
                    "topic": str(item.get("chunk_topic") or item.get("topic") or item.get("category") or "General"),
                    "language": str(item.get("chunk_language") or item.get("language") or "en"),
                    "level": str(item.get("level") or "All")
                }
                metadatas.append(meta)

            if texts:
                embeddings = self.embed_model.embed_documents(texts)
                self.collection.upsert(
                    ids=ids,
                    documents=texts,
                    embeddings=embeddings,
                    metadatas=metadatas
                )
                print(f"  Indexed {min(i + batch_size, total)}/{total}")

        print(f"Indexing complete! Total in collection: {self.collection.count()}")

    def retrieve(self, query: str, top_k: int = 5, level: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retrieve the top-k most relevant passages for a query."""
        if not self.collection.count():
            return []
        query_emb = self.embed_model.embed_query(query)
        
        where_filter = None
        if level and level.lower() in ["beginner", "intermediate", "advanced"]:
            # Optional soft filter if metadata contains level
            pass

        results = self.collection.query(
            query_embeddings=[query_emb],
            n_results=min(top_k, self.collection.count()),
            where=where_filter
        )

        retrieved = []
        if results and results.get("documents"):
            docs = results["documents"][0]
            metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)
            dists = results["distances"][0] if results.get("distances") else [0.0] * len(docs)
            
            for doc, meta, dist in zip(docs, metas, dists):
                retrieved.append({
                    "text": doc,
                    "metadata": meta,
                    "distance": dist
                })

        return retrieved

    def format_for_prompt(self, retrieved_items: List[Dict[str, Any]], max_chars: int = 700) -> str:
        """Format retrieved items into a strict grounding prompt block.

        Each passage is capped so the 4096-token context window still has
        room for a full 9-section lesson (BTEC chunks can be thousands of words).
        """
        if not retrieved_items:
            return "NO RETRIEVED CONTEXT AVAILABLE."

        blocks = []
        for i, it in enumerate(retrieved_items, 1):
            source = it["metadata"].get("source", "Technical Source")
            topic = it["metadata"].get("topic", "Automotive Electrical")
            text = (it.get("text") or "").strip()
            if len(text) > max_chars:
                text = text[:max_chars].rsplit(" ", 1)[0] + " ..."
            blocks.append(f"[SOURCE {i}: {source} | Topic: {topic}]\n{text}")

        return "\n\n---\n\n".join(blocks)

if __name__ == "__main__":
    rag = UnifiedRAG()
    print("ChromaDB current count:", rag.count())
