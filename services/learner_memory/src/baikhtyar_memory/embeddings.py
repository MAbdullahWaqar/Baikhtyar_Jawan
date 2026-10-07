"""CPU-only local embeddings. Runtime never downloads missing weights."""

import asyncio
import hashlib
import json
import threading
from importlib.resources import files
from pathlib import Path

from langchain_core.embeddings import Embeddings


def model_manifest() -> dict:
    return json.loads(files("baikhtyar_memory").joinpath("embedding_model.json").read_text())


def verify_model(model_dir: Path):
    """Verify the pinned ONNX model and tokenizer, including all file hashes."""
    for name, expected in model_manifest()["files"].items():
        path = model_dir / name
        if not path.is_file():
            raise FileNotFoundError("Local embedding files missing; run bj-memory prefetch-embeddings")
        if path.stat().st_size != expected["size"]:
            raise ValueError(f"Embedding file size mismatch: {name}")
        if "sha256" in expected:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            wanted = expected["sha256"]
        else:
            digest = hashlib.sha1(f"blob {expected['size']}\0".encode() + path.read_bytes()).hexdigest()
            wanted = expected["git_blob"]
        if digest != wanted:
            raise ValueError(f"Embedding file hash mismatch: {name}")


def prefetch_model(model_dir: Path):
    """Explicit opt-in download, separate from application startup/inference."""
    from huggingface_hub import snapshot_download

    manifest = model_manifest()
    snapshot_download(
        repo_id=manifest["repository"],
        revision=manifest["revision"],
        allow_patterns=list(manifest["files"]),
        local_dir=model_dir,
    )
    verify_model(model_dir)


class LocalEmbeddings(Embeddings):
    def __init__(self, model_dir: Path, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        if model_name != model_manifest()["model"]:
            raise ValueError("This local embedding adapter supports only the pinned MiniLM model")
        self.model_dir = model_dir
        self.model_name = model_name
        self._model = None
        self._lock = threading.Lock()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        with self._lock:
            if self._model is None:
                verify_model(self.model_dir)
                import onnxruntime
                from fastembed import TextEmbedding

                onnxruntime.disable_telemetry_events()
                self._model = TextEmbedding(
                    model_name=self.model_name,
                    specific_model_path=str(self.model_dir.resolve()),
                    cache_dir=str(self.model_dir.resolve()),
                    local_files_only=True,
                    providers=["CPUExecutionProvider"],
                    threads=2,
                )
            return [vector.tolist() for vector in self._model.embed(texts, batch_size=32)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]

    async def aembed_documents(self, texts: list[str]) -> list[list[float]]:
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text: str) -> list[float]:
        return (await self.aembed_documents([text]))[0]
