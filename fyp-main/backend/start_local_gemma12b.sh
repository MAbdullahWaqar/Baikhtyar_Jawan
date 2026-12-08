#!/usr/bin/env bash
# Launch local Ollama (from New Volume, zero /home disk usage) + Gemma 4 12B + Flask Backend
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export OLLAMA_MODELS="$BACKEND_DIR/models/ollama_store"
export OLLAMA_HOST="127.0.0.1:11434"
export OLLAMA_MAX_LOADED_MODELS=1
# Fit 100% of Gemma 4 12B QAT (49/49 layers) inside 8 GB RTX 4060 VRAM (zero CPU swap thrashing)
export OLLAMA_FLASH_ATTENTION=1
export OLLAMA_KV_CACHE_TYPE="q8_0"
export LLAMA_ARG_FIT_TARGET=384
export LLM_NUM_CTX="${LLM_NUM_CTX:-4096}"
export HF_HOME="$BACKEND_DIR/models/.hf_cache"
export SENTENCE_TRANSFORMERS_HOME="$BACKEND_DIR/models/.hf_cache"
export LOCAL_MODEL_NAME="gemma4:12b-it-qat"
export RAG_DEVICE="cpu"

OLLAMA_BIN="$BACKEND_DIR/models/ollama_runtime/bin/ollama"
if [ ! -x "$OLLAMA_BIN" ]; then
  OLLAMA_BIN="ollama"
fi

if ! curl -sf "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then
  echo "[Start] Launching local Ollama server (OLLAMA_MODELS=$OLLAMA_MODELS)..."
  nohup "$OLLAMA_BIN" serve > "$BACKEND_DIR/models/ollama.log" 2>&1 &
  for i in $(seq 1 30); do
    if curl -sf "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then
      echo "[Start] Ollama server online."
      break
    fi
    sleep 1
  done
fi

echo "[Start] Verifying local Gemma 4 12B ($LOCAL_MODEL_NAME)..."
"$OLLAMA_BIN" list | grep -q "$LOCAL_MODEL_NAME" || "$OLLAMA_BIN" pull "$LOCAL_MODEL_NAME"

echo "[Start] Launching Flask + LangGraph Pedagogical Backend on port ${PORT:-5000}..."
exec "$BACKEND_DIR/.venv_linux/bin/python" "$BACKEND_DIR/app.py"
