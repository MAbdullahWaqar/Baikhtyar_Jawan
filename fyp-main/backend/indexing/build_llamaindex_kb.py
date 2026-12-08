"""Build the LlamaIndex Parent–Child Shared Curriculum Index (ChromaDB v2 + Docstore + BM25).

Architecture:
1. Reads clean parent sections from `backend/data/processed_corpora/parent_sections.jsonl`
   (strictly Tier 1 Curricula + Tier 2 Technical Textbooks & Course Lessons; 0% QA leakage).
2. Creates LlamaIndex Parent `TextNode`s and stores them in `SimpleDocumentStore`
   (`backend/data/llamaindex_store/docstore.json`) for `AutoMergingRetriever`.
3. Splits strictly *within* each parent section using LlamaIndex `SentenceSplitter`
   (chunk_size=350 tokens, chunk_overlap=50 tokens) into linked Leaf `TextNode`s
   (`NodeRelationship.PARENT` -> parent_id, plus sibling `PREVIOUS`/`NEXT` links).
4. Embeds all Leaf `TextNode`s with `BAAI/bge-m3` (multilingual English + Urdu + Roman Urdu)
   on CPU (preserving GPU VRAM for Gemma 4 12B) into ChromaDB collection `auto_electrician_v2`
   at `backend/data/chroma_v2/` (leaving legacy `data/chroma_db/` untouched for A/B ablation).
5. Persists a domain-aware BM25 lexical index (`backend/data/llamaindex_store/bm25_index.pkl`)
   covering exact DTC codes, voltages, acronyms, and Urdu terms.
"""

from __future__ import annotations

import gc
import json
import os
import pickle
import re
import time
from pathlib import Path
from typing import Dict, Any, List

import requests
import torch

BACKEND_DIR = Path(__file__).resolve().parent.parent

# Pin HuggingFace cache onto New Volume (never fill /home!)
os.environ.setdefault("HF_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(BACKEND_DIR / "models" / ".hf_cache"))
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

import chromadb
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import Document, TextNode, NodeRelationship, RelatedNodeInfo
from llama_index.core.storage.docstore import SimpleDocumentStore
from rank_bm25 import BM25Okapi
from sentence_transformers import SentenceTransformer

PROCESSED_JSONL = BACKEND_DIR / "data" / "processed_corpora" / "parent_sections.jsonl"
CHROMA_V2_DIR = BACKEND_DIR / "data" / "chroma_v2"
STORE_DIR = BACKEND_DIR / "data" / "llamaindex_store"
COLLECTION_NAME = "auto_electrician_v2"
EMBED_MODEL_NAME = os.getenv("EMBED_MODEL_NAME", "BAAI/bge-m3")

# Domain-aware multilingual tokenizer preserving DTCs (P0075), specs (12.6V), and Urdu script
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[._-][A-Za-z0-9]+)*|[\u0600-\u06FF]+")
# Multilingual sentence splitter supporting both English (. ! ?) and Urdu (۔ ؟ !) boundaries
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?۔؟])\s+|\n+")


def split_sentences_multilingual(text: str) -> List[str]:
    parts = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text or "") if s and s.strip()]
    return parts or [text]


def tokenize_multilingual(text: str) -> List[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text or "") if len(t) >= 2]


def _unload_ollama_for_indexing() -> None:
    """Free RAM/VRAM occupied by Ollama before loading BGE-M3 for bulk indexing."""
    url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    model = os.getenv("LOCAL_MODEL_NAME", "gemma4:12b-it-qat")
    try:
        requests.post(
            f"{url}/api/generate",
            json={"model": model, "prompt": "", "keep_alive": 0},
            timeout=10,
        )
    except Exception:
        pass


def _load_sentence_transformer_safe(model_name: str, device: str) -> SentenceTransformer:
    """Load from local HF cache without triggering redundant safetensors re-downloads."""
    kwargs: Dict[str, Any] = {}
    if device.startswith("cuda"):
        kwargs["torch_dtype"] = torch.float16
    try:
        return SentenceTransformer(model_name, device=device, local_files_only=True, model_kwargs=kwargs)
    except Exception:
        return SentenceTransformer(model_name, device=device, model_kwargs=kwargs)


def build_index(
    chunk_size: int = 512,
    chunk_overlap: int = 64,
    embed_batch_size: int = 64,
    embed_device: str | None = None,
    max_parents: int | None = None,
) -> Dict[str, Any]:
    if not PROCESSED_JSONL.is_file():
        raise FileNotFoundError(
            f"Missing {PROCESSED_JSONL}. Run `python -m indexing.prepare_corpora` first."
        )

    CHROMA_V2_DIR.mkdir(parents=True, exist_ok=True)
    STORE_DIR.mkdir(parents=True, exist_ok=True)

    t0 = time.perf_counter()
    parent_rows: List[Dict[str, Any]] = []
    with PROCESSED_JSONL.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                parent_rows.append(json.loads(line))
    if max_parents is not None:
        parent_rows = parent_rows[:max_parents]

    print(f"[LlamaIndex] Loaded {len(parent_rows)} clean parent sections.", flush=True)

    splitter = SentenceSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        chunking_tokenizer_fn=split_sentences_multilingual,
    )
    docstore = SimpleDocumentStore()

    parent_nodes: List[TextNode] = []
    leaf_nodes: List[TextNode] = []
    parent_child_map: Dict[str, List[str]] = {}

    for row in parent_rows:
        parent_id = row["parent_id"]
        meta = {
            "parent_id": parent_id,
            "title": row["title"],
            "curriculum_body": row["curriculum_body"],
            "course_track": row["course_track"],
            "unit_or_module": row["unit_or_module"],
            "page_number": row["page_number"],
            "taxonomy_pillar": row["taxonomy_pillar"],
            "taxonomy_subtopic_id": row["taxonomy_subtopic_id"],
            "taxonomy_subtopic": row["taxonomy_subtopic"],
            "topic_type": row["topic_type"],
            "skill_level": row["skill_level"],
            "language": row["language"],
            "source_file": row["source_file"],
        }

        parent_node = TextNode(
            id_=parent_id,
            text=row["text"],
            metadata={**meta, "node_role": "parent"},
        )

        # Split strictly inside this parent section using LlamaIndex SentenceSplitter.
        # Pass empty metadata during splitting so metadata string length does not shrink
        # effective chunk_size (critical for Urdu text where tiktoken uses ~3 tokens/word).
        doc = Document(text=row["text"])
        raw_children = splitter.get_nodes_from_documents([doc])
        child_infos: List[RelatedNodeInfo] = []
        child_ids: List[str] = []

        for c_idx, ch in enumerate(raw_children, start=1):
            text_clean = (ch.get_content() or "").strip()
            if len(text_clean) < 50:
                continue
            leaf_id = f"{parent_id}::c{c_idx:02d}"
            leaf_meta = {
                **meta,
                "node_role": "leaf",
                "chunk_index": c_idx,
                "chunk_total": len(raw_children),
            }
            leaf_node = TextNode(
                id_=leaf_id,
                text=text_clean,
                metadata=leaf_meta,
            )
            leaf_node.relationships[NodeRelationship.PARENT] = RelatedNodeInfo(
                node_id=parent_id,
                metadata={"title": row["title"], "curriculum_body": row["curriculum_body"]},
            )
            if child_ids:
                prev_id = child_ids[-1]
                leaf_node.relationships[NodeRelationship.PREVIOUS] = RelatedNodeInfo(node_id=prev_id)
                leaf_nodes[-1].relationships[NodeRelationship.NEXT] = RelatedNodeInfo(node_id=leaf_id)

            leaf_nodes.append(leaf_node)
            child_ids.append(leaf_id)
            child_infos.append(RelatedNodeInfo(node_id=leaf_id))

        if not child_ids:
            continue

        parent_node.relationships[NodeRelationship.CHILD] = child_infos
        parent_nodes.append(parent_node)
        parent_child_map[parent_id] = child_ids

    # Persist parent + leaf hierarchy in LlamaIndex SimpleDocumentStore
    docstore.add_documents(parent_nodes + leaf_nodes)
    docstore_path = STORE_DIR / "docstore.json"
    docstore.persist(persist_path=str(docstore_path))

    # Save lightweight parent lookup & parent->children map for fast Auto-Merging at query time
    parent_lookup = {
        n.node_id: {
            "text": n.get_content(),
            "metadata": dict(n.metadata),
            "child_ids": parent_child_map[n.node_id],
        }
        for n in parent_nodes
    }
    with (STORE_DIR / "parent_map.json").open("w", encoding="utf-8") as f:
        json.dump(parent_lookup, f, ensure_ascii=False)

    print(
        f"[LlamaIndex] Created {len(parent_nodes)} parent nodes & {len(leaf_nodes)} leaf chunks "
        f"(saved docstore in {time.perf_counter() - t0:.1f}s).",
        flush=True,
    )

    # Build persistent BM25 lexical index over leaf nodes (including heading/module tokens!)
    t_bm25 = time.perf_counter()
    leaf_ids = [n.node_id for n in leaf_nodes]
    leaf_texts = [n.get_content() for n in leaf_nodes]
    leaf_metas = [dict(n.metadata) for n in leaf_nodes]
    tokenized_corpus = [
        tokenize_multilingual(f"{m.get('unit_or_module','')} {m.get('taxonomy_subtopic','')} {txt}")
        for m, txt in zip(leaf_metas, leaf_texts)
    ]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_payload = {
        "bm25": bm25,
        "leaf_ids": leaf_ids,
        "leaf_texts": leaf_texts,
        "leaf_metas": leaf_metas,
    }
    with (STORE_DIR / "bm25_index.pkl").open("wb") as f:
        pickle.dump(bm25_payload, f)
    print(f"[BM25] Built lexical index over {len(leaf_ids)} leaf chunks in {time.perf_counter() - t_bm25:.1f}s.", flush=True)

    # Free docstore, parent_lookup, and BM25 RAM before loading BGE-M3 so 14 GB laptops never OOM
    num_parents = len(parent_nodes)
    num_leaves = len(leaf_nodes)
    del docstore, parent_nodes, leaf_nodes, parent_lookup, parent_child_map, tokenized_corpus, bm25, bm25_payload, parent_rows
    gc.collect()
    _unload_ollama_for_indexing()

    if embed_device is None:
        embed_device = os.getenv("INDEX_EMBED_DEVICE") or ("cuda" if torch.cuda.is_available() else "cpu")
    if embed_device == "cpu":
        torch.set_num_threads(min(12, os.cpu_count() or 8))

    # Embed leaf nodes with BAAI/bge-m3 and upsert into fresh ChromaDB v2 collection
    t_emb = time.perf_counter()
    print(f"[Embeddings] Loading {EMBED_MODEL_NAME} on device='{embed_device}'...", flush=True)
    embed_model = _load_sentence_transformer_safe(EMBED_MODEL_NAME, embed_device)
    embed_model.max_seq_length = 512

    client = chromadb.PersistentClient(path=str(CHROMA_V2_DIR))
    # Recreate collection cleanly so no stale vectors remain
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "description": "LlamaIndex Parent-Child Auto Electrician KB (BTEC + TEVTA + NAVTTC + Textbooks + Leakage-Free Workshop Cases)",
            "embed_model": EMBED_MODEL_NAME,
        },
    )

    total = num_leaves
    for start in range(0, total, embed_batch_size):
        end = min(start + embed_batch_size, total)
        batch_ids = leaf_ids[start:end]
        batch_texts = leaf_texts[start:end]
        batch_metas = leaf_metas[start:end]
        # Prepend concise contextual header to embedding text for stronger retrieval
        embed_inputs = [
            f"{m.get('curriculum_body','')} | {m.get('unit_or_module','')} | {m.get('taxonomy_subtopic','')}\n{txt}"
            for m, txt in zip(batch_metas, batch_texts)
        ]
        vecs = embed_model.encode(
            embed_inputs,
            batch_size=embed_batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).tolist()
        clean_metas = [
            {k: (v if isinstance(v, (str, int, float, bool)) else str(v)) for k, v in m.items()}
            for m in batch_metas
        ]
        collection.add(
            ids=batch_ids,
            documents=batch_texts,
            embeddings=vecs,
            metadatas=clean_metas,
        )
        if end % (embed_batch_size * 10) == 0 or end == total:
            elapsed = time.perf_counter() - t_emb
            rate = end / max(elapsed, 0.1)
            print(f"  [Chroma v2] Embedded {end}/{total} leaves ({rate:.1f} chunks/s)", flush=True)

    summary = {
        "collection": COLLECTION_NAME,
        "chroma_dir": str(CHROMA_V2_DIR),
        "docstore_path": str(docstore_path),
        "bm25_path": str(STORE_DIR / "bm25_index.pkl"),
        "embed_model": EMBED_MODEL_NAME,
        "chunk_size_tokens": chunk_size,
        "chunk_overlap_tokens": chunk_overlap,
        "parent_nodes": num_parents,
        "leaf_nodes": num_leaves,
        "chroma_count": collection.count(),
        "total_seconds": round(time.perf_counter() - t0, 2),
    }
    with (STORE_DIR / "index_manifest.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print(f"[LlamaIndex] Index build complete: {summary}", flush=True)
    return summary


if __name__ == "__main__":
    build_index()
