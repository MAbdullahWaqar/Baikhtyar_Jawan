# Ba-Ikhtiyar Jawan — Pedagogical Reasoning Agent

An evidence-grounded, purely dynamic **Pedagogical Reasoning Agent** and **Hierarchical Multilingual RAG Pipeline** for **Auto Electrician** vocational training, aligned with **TEVTA** (3-Month, 6-Month, 1-Year OCR), **NAVTTC** (3-Month, 6-Month), and **UK BTEC** (Level 2 & Level 3 Electrical Units) curricula.

Powered **exclusively by local Gemma 4 12B QAT (`gemma4:12b-it-qat`)** via Ollama—zero cloud LLM dependencies—with native support for **English**, **Pakistani Urdu (`اردو`)**, and **Roman Urdu**.

---

## Key Highlights

- **2-Level Hierarchical Parent–Child Hybrid RAG (LlamaIndex + ChromaDB v2 + BM25):**
  - `7,680` clean parent sections in LlamaIndex `SimpleDocumentStore` → `23,518` fine-grained leaf chunks embedded with **`BAAI/bge-m3`** (1024-dim) + multilingual **BM25** lexical search.
  - Reciprocal Rank Fusion (RRF), curriculum track/level/intent boosting, and **Auto-Merging** (`≥ 2` sibling leaves promote to their full parent section).
- **Cross-Encoder Reranking & OOD Confidence Gate (`BAAI/bge-reranker-v2-m3`):**
  - **100.0% Out-of-Domain Refusal Recall (25/25)** with **483× score separation** (`0.6764` answerable vs. `0.0014` OOD at threshold `0.035`), bypassing the LLM completely on off-topic queries.
- **Purely Dynamic Local Gemma 4 12B Tutoring (~30 tok/s on RTX 4060 8 GB):**
  - Zero hardcoded 9-section templates; dynamically adapts across **5 modes** (*Interactive Lesson*, *Guided Diagnosis*, *Concept Explanation*, *Study Plan*, *Follow-up*), learner skill level, and recorded weaknesses.
  - Automatic workshop safety warnings (battery, SRS/airbag, ignition, overheating, fuel), inline curriculum citations, and **100% script purity** (0 Devanagari / stray Arabic in Roman Urdu; 0 Devanagari in Urdu).
- **Cryptographically Leakage-Free 350-Case QA Benchmark:**
  - All `350` frozen evaluation cases and held-out QA datasets (`01`, `06`, `07`, `08`, `09`, `Course*QAs`) are mathematically verified to have **0 leaked questions** inside ChromaDB v2.

---

## Architecture & Workflow

### End-to-End LangGraph Conditional Workflow
![Pedagogical Agent Workflow](presentation/assets/workflow_infographic.png)

### Technical Step-by-Step Answer Generation Pipeline
![Step-by-Step Technical Activity Diagram](presentation/assets/step_by_step_technical_diagram.png)

**Pipeline Stages (`fyp-main/backend/pedagogical_langgraph.py`):**
1. **`receive_context`** — Normalizes learner profile (`Beginner` / `Intermediate` / `Advanced`), language (`en` / `ur` / `roman_urdu`), course track, strengths, and weaknesses.
2. **`plan_pedagogy`** — Classifies dynamic mode (`interactive_lesson`, `guided_diagnosis`, `concept_explanation`, `study_plan`, `follow_up`) and maps the query to the 4-pillar Auto Electrician taxonomy (`theory` / `practical` / `both`).
3. **`retrieve_and_rerank`** — Runs multilingual query expansion → parallel `BAAI/bge-m3` dense + BM25 search → RRF + soft track/level/syllabus boost → LlamaIndex parent auto-merging → `BAAI/bge-reranker-v2-m3` scoring.
4. **Conditional Gate 1 (`evidence_gate`, threshold `0.035`)** — Branches directly to `honest_refusal` (0 LLM tokens spent) if evidence confidence is insufficient.
5. **`request_memory`** — Queries the Learner Memory hook (Rashid's module integration point).
6. **`generate_dynamic_response`** — Synthesizes an organic, cited, safety-aware tutoring response via local **`gemma4:12b-it-qat`** (`49/49` GPU layers, Flash Attention + `q8_0` KV cache).
7. **Conditional Gate 2 (`route_resources`) & `maintain_continuity`** — Invokes Uswa's Resource Agent only when requested/needed (skipped on follow-ups unless asked) and logs continuity state.

---

## Knowledge Base Composition (`auto_electrician_v2`)

| Layer (`curriculum_body`) | Source | Parent Sections | Notes |
| :--- | :--- | :---: | :--- |
| `TEXTBOOK` | `04_Textbook_English` | 2,842 | 214 boilerplate entries removed |
| `TEXTBOOK_UR` | `05_Textbook_Urdu` | 1,813 | 1,640 broken ASR fragments purged |
| `DIAGNOSTIC_CASE` | `02_QA_English_Diagnostic` (Train Split) | 1,176 | 5,838 non-`01` cases; 80 eval questions blocked |
| `COURSE_LESSON` | `fyp-main/content1..3` | 929 | 560 unique subtopics (1,068 3× tier duplicates removed) |
| `WORKSHOP_UR` | `03_QA_Urdu` (Train Split) | 588 | 3,500 cases; 23 eval questions blocked |
| `TEVTA` | 3-Month, 6-Month, **1-Year OCR** (`course3.pdf`) | 162 | All 31 scanned pages OCR'd via RapidOCR + PyMuPDF |
| `BTEC` | Level 2 (8 units) & Level 3 (4 units) | 126 | 17 non-electrical units filtered out |
| `NAVTTC` | 3-Month & 6-Month | 44 | 53 filler/typo lines cleaned |
| **Total Indexed** | **`auto_electrician_v2` (ChromaDB v2 + DocStore + BM25)** | **7,680 parents / 23,518 leaves** | **Eval Leakage Audit = `0`** |

**100% Held Out From RAG Index:** `01_QA_English_Conceptual.json`, `06_Reasoning_KTO_preference.jsonl`, `07_Senior_Bloom_QA.json` (used solely by `/api/pedagogical/quick-quiz` and eval), `08_Senior_Instruction_Tuning.json`, `09_Senior_Transcript_Chunks.json` (exported as 494 topics / 3,097 YouTube URLs to `uswa_youtube_seed_catalog.json`), `content*/Course*QAs.json`, and all 350 frozen benchmark cases.

---

## Evaluation & Benchmark Results

### Retrieval Ablation (350 Frozen Leakage-Free QA Cases)
![Retrieval Ablation Chart](presentation/assets/ablation_metrics_chart.png)

| Configuration | Hit@5 | MRR@5 | Gold Term Recall@5 | Urdu Workshop Hit@5 | Roman Urdu Hit@5 | OOD Refusal Recall |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Config A:** Legacy MiniLM (3,898 docs, No Reranker) | 77.8% | 0.698 | 42.4% | 1.7% | 85.0% | — |
| **Config B:** LlamaIndex Hybrid (`bge-m3` + BM25 + Auto-Merge) | 97.2% | 0.954 | 71.6% | 98.3% | 95.0% | 4.0% (1/25) |
| **Config C (Deployed):** Hybrid + `bge-reranker-v2-m3` + Gate (`0.035`) | **96.9%** | **0.926** | **70.6%** | **98.3%** | **93.3%** | **100.0% (25/25)** |

### End-to-End Local Gemma 4 12B Generation (14 Stratified Held-Out Cases)
- **Answerable Not-Refused Rate:** `100.0%` (12/12)
- **Inline Curriculum Citation Rate:** `100.0%` (12/12)
- **Purely Dynamic Output (0% Hardcoded 9-Section Template):** `100.0%` (14/14)
- **Urdu & Roman Urdu Script Purity:** `100.0%` (0 Devanagari / 0 stray Arabic)
- **Clean Completion (`done_reason=stop`, zero truncation):** `100.0%` (12/12)
- **OOD Refusal Accuracy:** `100.0%` (2/2)
- **Mean GPU Decoding Speed (RTX 4060 8 GB):** **`29.69 tok/s`**
- **Automated Test Suite (`pytest`):** **`14 / 14 PASSED`**

Full metrics and predictions: `fyp-main/backend/data/eval/evaluation_report.md` and `presentation/Sample_Queries_Full_Responses.md`.

---

## Repository Structure

```text
Baikhtyar_Jawan/
├── README.md                                  # This file
├── presentation/                              # Supervisor progress deck, script & visuals
│   ├── BaIkhtyar_Jawan_Pedagogical_Agent_Presentation.pptx
│   ├── Presentation_Speaker_Script.md         # Slide-by-slide speaker notes & Q&A defense
│   ├── Sample_Queries_Full_Responses.md       # Unabridged live Gemma 4 12B sample answers
│   ├── sample_queries_results.json            # Raw live traces & telemetry for 6 demo queries
│   ├── generate_diagrams.py                   # 260-DPI infographic & chart generator
│   ├── build_presentation.py                  # Automated PowerPoint & handout builder
│   └── assets/                                # High-DPI workflow, pipeline & ablation PNGs
└── fyp-main/
    ├── app/pedagogical-demo/page.tsx          # Dynamic Next.js Pedagogical Demo UI
    └── backend/
        ├── start_local_gemma12b.sh            # One-command local Ollama + Gemma 4 12B + Flask launcher
        ├── download_models.py                 # Downloads BGE-M3 & reranker into local cache
        ├── llm_client.py                      # Local Gemma 4 12B QAT Ollama client (exclusive)
        ├── pedagogical_langgraph.py           # 7-node conditional LangGraph StateGraph
        ├── pedagogical_agent.py               # Learner memory & Resource Agent hooks
        ├── app.py                             # Unified Flask API (boots cleanly even if MongoDB offline)
        ├── prompts/pedagogical_prompts.py     # Purely dynamic multilingual tutoring prompts & safety rules
        ├── indexing/
        │   ├── curriculum_taxonomy.json       # 4-Pillar Auto Electrician ontology
        │   ├── taxonomy_mapper.py             # Taxonomy & theory/practical classifier
        │   ├── ocr_tevta_1yr.py               # Local RapidOCR + PyMuPDF extractor for course3.pdf
        │   ├── prepare_corpora.py             # Cleaning, deduplication & cryptographic anti-leakage builder
        │   └── build_llamaindex_kb.py         # Builds ChromaDB v2 + LlamaIndex DocStore + BM25
        ├── retrieval/
        │   └── hybrid_rerank_rag.py           # Hybrid BGE-M3 + BM25 + Auto-Merging + Reranker + OOD Gate
        ├── eval/
        │   ├── build_qa_benchmark.py          # Generates frozen 350-case QA benchmark
        │   └── run_qa_evaluation.py           # Two-stage CLI evaluator (`retrieval` GPU + `e2e` Gemma)
        ├── tests/
        │   └── test_pedagogical_system.py     # 14 unit, anti-leakage, RAG & live LangGraph tests
        └── resource_agent/config/config.yaml  # Resource Agent config (aligned to gemma4:12b-it-qat)
```

---

## Quick Start

### 1. Launch Local Gemma 4 12B + Flask Pedagogical Backend
The startup script keeps all Ollama and HuggingFace caches inside `fyp-main/backend/models/` and configures `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q8_0`, and `LLAMA_ARG_FIT_TARGET=384` so all **49/49 layers** of `gemma4:12b-it-qat` fit inside 8 GB VRAM:

```bash
cd fyp-main/backend
./start_local_gemma12b.sh
```

> **Note for 48 GB+ GPU servers (e.g., Pegasus A6000):** Export `RAG_DEVICE=cuda` and `LLM_NUM_CTX=8192` to run both BGE-M3 retrieval/reranking (`<0.7s`) and Gemma 4 12B on GPU simultaneously.

### 2. Query the Pedagogical Agent via REST API

```bash
# Check health, model, and index counts
curl http://127.0.0.1:5000/api/pedagogical/status

# Ask a live workshop question (supports en | ur | roman_urdu)
curl -X POST http://127.0.0.1:5000/api/pedagogical/explain \
  -H "Content-Type: application/json" \
  -d '{
    "query": "My car is not starting in the morning, what should I do?",
    "skill_level": "Beginner",
    "preferred_language": "en",
    "course_track": "auto"
  }'
```

**Available Pedagogical Endpoints (`fyp-main/backend/app.py`):**
- `GET /api/pedagogical/status` — Ollama/Gemma 4 12B status and ChromaDB v2 leaf/parent counts
- `POST /api/pedagogical/lesson-plan` — Purely dynamic interactive lesson or study plan
- `POST /api/pedagogical/explain` — Dynamic explanation, guided diagnosis, or follow-up Q&A
- `POST /api/pedagogical/quick-quiz` — 3 Bloom-graded self-check questions from held-out `07_Senior_Bloom_QA`
- `POST /api/personalize/content` & `POST /api/sparky/chat` — Unified onto the same LangGraph + Gemma 4 12B engine

### 3. Run Tests & Reproducible Evaluation

```bash
cd fyp-main/backend
export PYTHONPATH=.
export HF_HOME=models/.hf_cache
export SENTENCE_TRANSFORMERS_HOME=models/.hf_cache
export LOCAL_MODEL_NAME=gemma4:12b-it-qat

# Run all 14 automated tests (with Ollama running)
RAG_DEVICE=cpu .venv_linux/bin/python -m pytest -v tests/test_pedagogical_system.py

# Stage 1: 350-case retrieval ablation on GPU (stop Ollama first on 8 GB GPUs)
RAG_DEVICE=cuda .venv_linux/bin/python -m eval.run_qa_evaluation retrieval

# Stage 2: End-to-end local Gemma 4 12B evaluation (start Ollama first)
.venv_linux/bin/python -m eval.run_qa_evaluation e2e
```

### 4. Rebuild Knowledge Base from Scratch (Optional)

```bash
cd fyp-main/backend
export PYTHONPATH=. HF_HOME=models/.hf_cache SENTENCE_TRANSFORMERS_HOME=models/.hf_cache
.venv_linux/bin/python -m indexing.ocr_tevta_1yr
.venv_linux/bin/python -m eval.build_qa_benchmark
.venv_linux/bin/python -m indexing.prepare_corpora
RAG_DEVICE=cuda .venv_linux/bin/python -m indexing.build_llamaindex_kb
```

---

## Remaining Integration Roadmap

- [ ] **Learner Memory Plug-In (Rashid):** Connect `node_request_memory` / `maintain_continuity` to the persistent learner mastery store.
- [ ] **Resource Agent Live Sync (Uswa):** End-to-end integration test with Uswa's Resource Agent and `uswa_youtube_seed_catalog.json`.
- [ ] **SSE Token Streaming & Multi-Turn History:** Stream Gemma 4 12B tokens to the frontend (~1s time-to-first-token) and upgrade `prior_context` to structured `messages[]`.
- [ ] **Production GPU Hosting:** Deploy with `RAG_DEVICE=cuda` + `LLM_NUM_CTX=8192` on a high-VRAM server (e.g., Pegasus A6000) for `<0.7s` retrieval.
- [ ] **Vocational Trainee Pilot Evaluation:** Conduct blind human/instructor evaluation with Auto Electrician trainees for the final FYP thesis.
