# Ba-Ikhtiyar Jawan — Unified Multilingual Auto Electrician AI Platform

An integrated, 100% local vocational training platform for **Auto Electrician** trainees (aligned with **TEVTA**, **NAVTTC**, and **UK BTEC** curricula) across **English**, **Pakistani Urdu (`اردو`)**, and **Roman Urdu**.

Combines all three multi-agent FYP modules on **one shared local Gemma 4 12B QAT backbone**:
1. **Pedagogical Reasoning Agent (`fyp-main/backend/pedagogical_langgraph.py`)** — 2-level Hierarchical LlamaIndex Parent–Child Hybrid RAG (`7,680` parents / `23,518` `BAAI/bge-m3` leaves + BM25 + Auto-Merging) + `BAAI/bge-reranker-v2-m3` + OOD Safety Gate (`0.035`) + purely dynamic tutoring prompts.
2. **LangMem Learner Memory (`services/learner_memory/`)** — PostgreSQL + pgvector stores each learner’s profile and memories. Onboarding initializes the profile, and Sparky exchanges feed it through `TutorArchive`.
3. **Local-First Resource Agent (`fyp-main/backend/resource_agent/`)** — Curriculum catalogue + open-source web search (DDGS) recommending verified videos, articles, and reference PDFs.

---

## Key Verified Metrics (350-Case Leakage-Free Benchmark)

| Metric | Legacy Baseline | Upgraded Unified Engine |
| :--- | :---: | :---: |
| **Overall Retrieval Hit@5** | 77.8% | **96.9%** |
| **Overall MRR@5** | 0.698 | **0.926** |
| **Urdu Workshop Hit@5** | 1.7% | **98.3%** (`+96.6 pts`) |
| **English Diagnostic Hit@5 / MRR@5** | 100% / 0.875 | **100.0% / 0.994** |
| **OOD Refusal Recall (25 OOD cases)** | 4.0% (no reranker) | **100.0% (25/25, 483× separation)** |
| **Dynamic / Cited / Script-Pure Generation** | Rigid 9-sec template | **100% Dynamic, 100% Cited, 100% Pure** |
| **Local GPU Throughput (RTX 4060 8 GB)** | — | **~30 tok/s** (49/49 GPU layers, `q8_0` KV) |

---

## Local Services & Shared Inference Queue

All LLM calls (Pedagogical Agent, Sparky, Lesson Personalization, Quiz Judging, and background LangMem Memory consolidation) share one local **Gemma 4 12B QAT** server fronted by `inference_gateway.py` (prioritizing interactive student replies ahead of background memory jobs):

| Service | Loopback Address | Purpose |
| :--- | :--- | :--- |
| Next.js Frontend | `127.0.0.1:3000` | Web app (`/onboarding`, `/dashboard`, `/sparky`, `/pedagogical-demo`, `/course1..3`) |
| Flask Backend | `127.0.0.1:5000` | Unified API (`/api/pedagogical/*`, `/api/sparky/*`, `/api/personalize/*`) |
| Inference Gateway | `127.0.0.1:8080/v1` | Priority-queued OpenAI-compatible proxy (`learner-backbone`) |
| Local Gemma 4 12B | `127.0.0.1:11434` (Ollama) or `:8081` (`llama.cpp`) | Single loaded Gemma 4 12B QAT model in VRAM |
| MongoDB | `127.0.0.1:27018` (or `:27017`) | Accounts, course subtopics, durable `sparky_turns` |
| PostgreSQL + pgvector | `127.0.0.1:55433` | LangMem persistent learner memory (`baikhtyar_memory`) |

---

## Quick Local Setup

### MVP launcher with llama.cpp

`scripts/local.py` starts MongoDB, PostgreSQL with pgvector, `llama.cpp`, the inference gateway, Flask, Next.js, and the LangMem worker. Pass `--model-file` to use an existing GGUF.

```sh
python3 scripts/local.py --download-models
python3 scripts/local.py
```

### Learner onboarding

Create a new account to open the required setup. Urdu is selected by default, and learners can switch to English or Roman Urdu from the language question. The form also asks for a teaching style, starting level, optional experience, and a written answer about goals, strengths, and difficulties. Each written field accepts up to 400 words. [Open local registration](http://localhost:3000/register)

Learners can resume their saved draft after signing in. The app saves preset choices, normalizes written answers to English, and waits for LangMem to prepare the initial profile before unlocking lessons and Sparky.

### Temporary Ollama testing

`start_local_gemma12b.sh` runs the local Ollama model `gemma4:12b-it-qat` behind the shared gateway with the Flask backend. Onboarding also requires the LangMem worker, which the script starts when PostgreSQL and the embedding cache are configured. Start the frontend with `npm run dev` from `fyp-main`.

```sh
cd fyp-main/backend
./start_local_gemma12b.sh
```

See `docs/MEMORY_INTEGRATION.md` for LangMem learner memory architecture and CLI tools (`bj-memory`), and `fyp-main/RESOURCE-AGENT.md` / `fyp-main/backend/resource_agent/README.md` for Uswa's local-first Curriculum Catalogue + DDGS Resource Agent (`ddgs==9.16.1`).

---

## Automated Verification Suites

```sh
cd fyp-main/backend
export PYTHONPATH=. HF_HOME=models/.hf_cache SENTENCE_TRANSFORMERS_HOME=models/.hf_cache

# 1. Pedagogical Reasoning Agent + Hybrid RAG + Anti-Leakage + OOD Gate (14 tests)
RAG_DEVICE=cpu .venv_linux/bin/python -m pytest -v tests/test_pedagogical_system.py

# 2. Inference queue, language layer, tutoring flow, and onboarding
.venv_linux/bin/python -m pytest -v tests/test_tutor_flow.py tests/test_onboarding.py

# 3. Resource Agent Local-First Catalogue + Web Providers + Ranking (70 tests)
PYTHONPATH=.:resource_agent .venv_linux/bin/python -m pytest -v \
  resource_agent/tests/test_resource_search.py \
  resource_agent/tests/test_pipeline_stages.py \
  resource_agent/tests/test_web_retrieval.py
```
