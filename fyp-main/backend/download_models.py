"""Download and verify all local models for the Pedagogical Reasoning Agent:
1. Local Gemma 4 12B QAT (`gemma4:12b-it-qat`) via Ollama (stored on New Volume)
2. Multilingual Embeddings (`BAAI/bge-m3`)
3. Multilingual Cross-Encoder Reranker (`BAAI/bge-reranker-v2-m3`)
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
MODELS_DIR = BACKEND_DIR / "models"
HF_CACHE = MODELS_DIR / ".hf_cache"
OLLAMA_BIN = MODELS_DIR / "ollama_runtime" / "bin" / "ollama"
OLLAMA_STORE = MODELS_DIR / "ollama_store"

os.environ.setdefault("HF_HOME", str(HF_CACHE))
os.environ.setdefault("SENTENCE_TRANSFORMERS_HOME", str(HF_CACHE))
os.environ.setdefault("OLLAMA_MODELS", str(OLLAMA_STORE))

GEMMA_TAG = os.getenv("LOCAL_MODEL_NAME", "gemma4:12b-it-qat")
EMBED_MODEL = os.getenv("EMBED_MODEL_NAME", "BAAI/bge-m3")
RERANK_MODEL = os.getenv("RERANK_MODEL_NAME", "BAAI/bge-reranker-v2-m3")


def ensure_gemma_12b() -> None:
    ollama_cmd = str(OLLAMA_BIN) if OLLAMA_BIN.is_file() else "ollama"
    print(f"[Models] Pulling local Gemma 4 12B via Ollama: {GEMMA_TAG}", flush=True)
    env = dict(os.environ)
    env["OLLAMA_MODELS"] = str(OLLAMA_STORE)
    subprocess.run([ollama_cmd, "pull", GEMMA_TAG], env=env, check=True)
    print(f"[Models] Verified Ollama model: {GEMMA_TAG}", flush=True)


def ensure_retrieval_models() -> None:
    from sentence_transformers import CrossEncoder, SentenceTransformer

    HF_CACHE.mkdir(parents=True, exist_ok=True)
    print(f"[Models] Pre-fetching multilingual embedding model: {EMBED_MODEL}", flush=True)
    SentenceTransformer(EMBED_MODEL, device="cpu")
    print(f"[Models] Pre-fetching multilingual reranker model: {RERANK_MODEL}", flush=True)
    CrossEncoder(RERANK_MODEL, device="cpu")
    print("[Models] Embedding + Reranker ready!", flush=True)


if __name__ == "__main__":
    ensure_gemma_12b()
    ensure_retrieval_models()
    print("\nAll Pedagogical Reasoning Agent models are downloaded and verified locally!")
