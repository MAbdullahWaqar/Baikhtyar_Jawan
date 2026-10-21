# Baikhtyar Jawan

Multilingual automotive-electrician learning platform. Next.js/Flask prototype:
`fyp-main/`. Independent LangMem learner memory: `services/learner_memory/`.

All language generation now uses **one llama.cpp server**: official Google Gemma
4 12B QAT Q4 text GGUF, with E4B Q8 as backup. Tutoring, personalization, quiz
judging, Sparky, resource-agent decisions and memory updates share
`http://127.0.0.1:8080/v1`, alias `learner-backbone`. No Ollama or Gemini service/key
is required. MiniLM embeddings run on CPU, not another generation engine.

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
initializes databases, seeds a fresh curriculum index and starts llama.cpp,
Flask, Next.js and the memory worker. Open **http://localhost:3000**; keep the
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
| llama.cpp | `127.0.0.1:8080` | All generation; one 8192-token slot |
| MongoDB | `127.0.0.1:27018` | Existing prototype account/course/session data |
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

## Memory integration and scope

Read [the teammate integration guide](docs/MEMORY_INTEGRATION.md). Memory is a
trusted-backend Python API, not a public endpoint. Starting its worker **does not
automatically wire prototype chat/frontend routes to it**; the team still needs
to add ingestion/context calls.

One server queues callers, but there is no tutor-priority scheduler yet. Memory
updates are eventually consistent. Vetted memory/task prompts are unchanged.
Memory qualification does not establish tutor, judge or resource-controller
quality on 12B; those components need their own evaluations.

`.local/`, private `.local-notes/`, weights, secrets, databases and logs must not
be pushed. Qualification tests, experiments, proposal documents and private
development documentation are kept locally and are not part of this branch.
The launcher does not commit, push or change Git configuration.
