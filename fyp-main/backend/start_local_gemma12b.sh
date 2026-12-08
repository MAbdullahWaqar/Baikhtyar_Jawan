#!/usr/bin/env bash
# Unified Ba-Ikhtiyar Jawan Launcher (Pedagogical Agent + LangMem Memory + Resource Agent)
# Reuses already-downloaded local Ollama Gemma 4 12B QAT (zero 7 GB duplicate download)
# and puts all caches/models on the repo volume (zero /home disk usage).
set -euo pipefail

BACKEND_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$BACKEND_DIR/../.." && pwd)"
PY="$BACKEND_DIR/.venv_linux/bin/python"
BJ_MEMORY="$BACKEND_DIR/.venv_linux/bin/bj-memory"

export PYTHONPATH="$BACKEND_DIR"
export OLLAMA_MODELS="$BACKEND_DIR/models/ollama_store"
export OLLAMA_HOST="127.0.0.1:11434"
export OLLAMA_MAX_LOADED_MODELS=1
export OLLAMA_FLASH_ATTENTION=1
export OLLAMA_KV_CACHE_TYPE="q8_0"
export LLAMA_ARG_FIT_TARGET=384
export LLM_NUM_CTX="${LLM_NUM_CTX:-4096}"
export HF_HOME="$BACKEND_DIR/models/.hf_cache"
export SENTENCE_TRANSFORMERS_HOME="$BACKEND_DIR/models/.hf_cache"
export LOCAL_MODEL_NAME="${LOCAL_MODEL_NAME:-gemma4:12b-it-qat}"
export RAG_DEVICE="${RAG_DEVICE:-cpu}"

# Unified priority-queued inference gateway (shared by Pedagogical, Sparky, Quiz, Personalize & LangMem)
export BJ_LLAMA_UPSTREAM_URL="http://127.0.0.1:11434"
export BJ_UPSTREAM_MODEL="$LOCAL_MODEL_NAME"
export LLAMA_CPP_BASE_URL="http://127.0.0.1:8080/v1"
export LLAMA_CPP_MODEL="learner-backbone"
export LLAMA_CPP_CONTEXT_TOKENS="$LLM_NUM_CTX"
export BJ_MEMORY_LLAMA_URL="$LLAMA_CPP_BASE_URL"
export BJ_MEMORY_LLAMA_MODEL="$LLAMA_CPP_MODEL"
export BJ_MEMORY_CONTEXT_TOKENS="$LLM_NUM_CTX"
export BJ_MEMORY_MAX_OUTPUT_TOKENS="${BJ_MEMORY_MAX_OUTPUT_TOKENS:-1024}"
export BJ_MEMORY_HISTORY_CHAR_BUDGET="${BJ_MEMORY_HISTORY_CHAR_BUDGET:-4000}"
export BJ_MEMORY_EMBEDDING_CACHE="$BACKEND_DIR/models/.fastembed_cache"

mkdir -p "$BACKEND_DIR/models" "$BJ_MEMORY_EMBEDDING_CACHE"

# 1. Start Docker MongoDB (:27018) & PostgreSQL+pgvector (:55433) if Docker is available
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  PG_PASS="${BJ_PG_PASS:-baikhtyar_local_pg}"
  export MONGODB_URI="${MONGODB_URI:-mongodb://127.0.0.1:27018}"
  export BJ_MEMORY_DATABASE_URL="${BJ_MEMORY_DATABASE_URL:-postgresql://baikhtyar:${PG_PASS}@127.0.0.1:55433/baikhtyar_memory}"

  if ! docker ps --format '{{.Names}}' | grep -qx 'bj-mongo-local'; then
    echo "[Start 1/5] Starting MongoDB container on 127.0.0.1:27018..."
    docker start bj-mongo-local >/dev/null 2>&1 || \
      docker run -d --name bj-mongo-local -p 127.0.0.1:27018:27017 -v bj_mongo_data:/data/db mongo:8.0 --wiredTigerCacheSizeGB 0.5 >/dev/null
  fi
  if ! docker ps --format '{{.Names}}' | grep -qx 'bj-pgvector-local'; then
    echo "[Start 1/5] Starting PostgreSQL+pgvector container on 127.0.0.1:55433..."
    docker start bj-pgvector-local >/dev/null 2>&1 || \
      docker run -d --name bj-pgvector-local -p 127.0.0.1:55433:5432 \
        -e POSTGRES_USER=baikhtyar -e POSTGRES_PASSWORD="$PG_PASS" -e POSTGRES_DB=baikhtyar_memory \
        -v bj_pgvector_data:/var/lib/postgresql/data pgvector/pgvector:pg16 >/dev/null
  fi
  for i in $(seq 1 20); do
    docker exec bj-pgvector-local pg_isready -U baikhtyar -d baikhtyar_memory >/dev/null 2>&1 && break
    sleep 1
  done
  if [ -x "$BJ_MEMORY" ]; then
    echo "[Start 1/5] Initializing LangMem Postgres schema (idempotent)..."
    "$BJ_MEMORY" init-db >/dev/null 2>&1 || true
  fi
fi

# 2. Local Ollama (Gemma 4 12B QAT, 49/49 GPU layers)
OLLAMA_BIN="$BACKEND_DIR/models/ollama_runtime/bin/ollama"
[ -x "$OLLAMA_BIN" ] || OLLAMA_BIN="ollama"
if ! curl -sf "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1; then
  echo "[Start 2/5] Launching local Ollama server (OLLAMA_MODELS=$OLLAMA_MODELS)..."
  nohup "$OLLAMA_BIN" serve > "$BACKEND_DIR/models/ollama.log" 2>&1 &
  for i in $(seq 1 30); do
    curl -sf "http://$OLLAMA_HOST/api/tags" >/dev/null 2>&1 && break
    sleep 1
  done
fi
"$OLLAMA_BIN" list | grep -q "$LOCAL_MODEL_NAME" || "$OLLAMA_BIN" pull "$LOCAL_MODEL_NAME"

# 3. Shared Inference Priority Gateway (:8080/v1)
if ! curl -sf "http://127.0.0.1:8080/health" >/dev/null 2>&1; then
  echo "[Start 3/5] Launching shared inference_gateway on 127.0.0.1:8080/v1..."
  nohup "$PY" "$BACKEND_DIR/inference_gateway.py" > "$BACKEND_DIR/models/gateway.log" 2>&1 &
  for i in $(seq 1 20); do
    curl -sf "http://127.0.0.1:8080/health" >/dev/null 2>&1 && break
    sleep 1
  done
fi

# 4. LangMem Memory Background Worker (when Postgres + embedding cache are ready)
if [ -n "${BJ_MEMORY_DATABASE_URL:-}" ] && [ -x "$BJ_MEMORY" ] && find "$BJ_MEMORY_EMBEDDING_CACHE" -maxdepth 3 -name "*.onnx" -print -quit 2>/dev/null | grep -q .; then
  if ! pgrep -f "bj-memory worker" >/dev/null 2>&1; then
    echo "[Start 4/5] Launching LangMem Learner Memory worker..."
    nohup "$BJ_MEMORY" worker > "$BACKEND_DIR/models/memory_worker.log" 2>&1 &
  fi
fi

# 5. Unified Flask Backend (:5000)
echo "[Start 5/5] Launching Unified Flask Backend (Pedagogical + Memory + Resource Agent) on port ${PORT:-5000}..."
exec "$PY" "$BACKEND_DIR/app.py"
