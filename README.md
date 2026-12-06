# Baikhtyar Jawan

Multilingual automotive-electrician learning platform. The Next.js and Flask app
lives in `fyp-main/`. LangMem learner memory lives in `services/learner_memory/`.

All language generation now uses **one llama.cpp server**: official Google Gemma
4 12B QAT Q4 text GGUF, with E4B Q8 as backup. Tutoring, personalization, quiz
judging, resource-agent decisions and memory updates share the local inference
queue at `http://127.0.0.1:8080/v1`, alias `learner-backbone`. MiniLM embeddings
run on CPU.

## Quick local setup

Prerequisites: **Python 3.12+**, Docker Desktop or running Podman, internet for
initial installation and sufficient disk for dependencies plus a ~7 GB GGUF.
NVIDIA users need a driver compatible with bundled CUDA 13.4; otherwise supply
your own **llama.cpp b11429** build. Tested hardware: RTX 5060 8 GB, 16 GB RAM.
CPU fallback is slower and still needs sufficient RAM. Official assets support
Linux/Windows x64 and Apple Silicon macOS; other architectures need a supplied
binary. Other OS paths have not yet been physically tested.

From the repository root (Windows: `python` instead of `python3`):

```sh
python3 scripts/local.py --download-models
# Downloads selected text GGUF + pinned CPU embeddings, then EXITS.
# Once complete:
python3 scripts/local.py
```

The first command also prepares dependencies and the runtime. The second
initializes databases, seeds a fresh curriculum index and starts llama.cpp, the
inference queue, Flask, Next.js and the memory worker. Open **http://localhost:3000** and keep the
launcher running. Ctrl+C stops its processes. Databases/volumes are preserved.

Google may require accepting the Gemma license/access conditions on
[Hugging Face](https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf).
If needed, provide `HF_TOKEN` in your environment; never commit it. Model revisions
and checksums are pinned. Only the exact GGUF is downloaded, never the multimodal
repository/projector; embedding downloads are explicit, not part of inference.

Variations of the same script:

```sh
# Dependencies/runtime only, no model weights or services:
python3 scripts/local.py --setup-only

# Reuse existing GGUF and b11429 binary, without copying/downloading weights:
python3 scripts/local.py --model-file /path/gemma-4-12b-it-qat-q4_0.gguf \
  --llama-server /path/llama-server --library-dir /path/cuda-libraries

# Backup: download (exits), then start instead of 12B:
python3 scripts/local.py --model e4b-q8 --download-models
python3 scripts/local.py --model e4b-q8

# Explicit CPU fallback:
python3 scripts/local.py --backend cpu

# Backend/memory development without installing or running the frontend:
python3 scripts/local.py --backend-only
```

uv and Node.js 22 are installed checkout-locally if suitable versions are missing.
Python environments are isolated; memory uses its lockfile and the backend uses
its constraints. Frontend installation uses `npm ci`. Nothing is installed
system-wide; existing frontend/backend `.env` files are not overwritten.

## Local services and generated files

| Service | Loopback address | Purpose |
| --- | --- | --- |
| Next.js | `127.0.0.1:3000` | Frontend |
| Flask | `127.0.0.1:5000` | Existing app API |
| Inference queue | `127.0.0.1:8080` | Shared endpoint for app and worker generation |
| llama.cpp | `127.0.0.1:8081` | One loaded model and one 8192-token slot |
| MongoDB | `127.0.0.1:27018` | Accounts, course data and durable chat exchanges |
| PostgreSQL + pgvector | `127.0.0.1:55433` | Dedicated learner memory |

Config/random PostgreSQL password, weights, environments, archives, Chroma index
and logs live under ignored **`.local/`**. Container/volume names are checkout-specific.
These are development databases, not production-secured services; never expose
their ports publicly. Ports in the managed launcher are fixed. Occupied ports
cause an error, without stopping another person's service. Inspect `.local/logs/`
when a child fails. Re-running preserves data; migrations are idempotent. Failed
startup cleans up owned processes; already-running reused containers are left up.

Use `.local/local.env` for integration configuration. Set `TAVILY_API_KEY` there
or in your environment for live resource search; otherwise recommendations may
be empty. Legacy Pinecone/Elasticsearch retrieval is optional and needs
`fyp-main/backend/requirements-hybrid-rag.txt`, separately configured indexes,
keys and CPU models. The launcher does not provision that optional pipeline.
Default local curriculum retrieval reuses verified MiniLM and existing BTEC chunks
in a **fresh** `.local/rag/` index; old Chroma indexes remain untouched.

## Learner turns

Sign in and open Sparky to use the tutor. The language layer uses the shared
local Gemma model to normalize English, Urdu and Roman Urdu queries before
planning, curriculum and resource retrieval, and memory lookup. The tutor
writes its answer in English, then delivers it in the language saved in the
learner's memory profile. The account language is the fallback for a profile
without a saved preference. A request such as “answer this one in English”
applies to the current reply. An explicit ongoing preference is saved through
the background memory update.

Sparky keeps the original question, the delivered reply and their English
versions. If localization fails, the learner can retry the saved English
answer. Personalized lessons and quiz feedback also reuse their English output
on a translation retry. Quiz answers are normalized before grading.
Sign in again if your existing browser session predates signed learner sessions.

The inference queue gives learner-facing calls priority. When both queues have
work, the oldest background call can run after four learner-facing calls.
Priority applies between completions. Memory updates are eventually consistent,
so Sparky includes recent dialogue on each turn. Read the
[memory integration guide](docs/MEMORY_INTEGRATION.md) for the service contract.

`.local/`, private `.local-notes/`, weights, secrets, databases and logs must not
be pushed. Qualification tests, experiments, proposal documents and private
development documentation are kept locally and are not part of this branch.
The launcher does not commit, push or change Git configuration.
