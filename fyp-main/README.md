# TeachUs — Pedagogical Tutor + Resource Agent (Module 2)

Local vocational tutor for auto-electrician trainees. A **teacher model** writes the lesson from BTEC/NAVTTC curriculum. A **small Qwen instruct model** (optional) plus Tavily finds one video, one article, and one free PDF. Nothing in this module calls a cloud LLM for teaching.

Demo: [http://localhost:3000/pedagogical-demo](http://localhost:3000/pedagogical-demo)

Longer process note: `PEDAGOGICAL-AND-RESOURCE-AGENT.md`  
PPT speaker script: `PEDAGOGICAL-AND-RESOURCE-AGENT-PPT-SCRIPT.md`

---

## Why these two models only

We did **not** use one model for everything, and we did **not** use a 7B/14B pair. The split is:

| Role | Model (what we chose) | Job |
| --- | --- | --- |
| Teacher | **Gemma 4 E4B** (`gemma4:e4b`) | Long, grounded lessons and diagnostic Q&A (Roman Urdu / English / Urdu) |
| Resource controller | **Qwen2.5-3B-Instruct** (`qwen2.5:3b-instruct-q4_K_M`, ~1.9 GB) | Short JSON: what to search, whether to open a page, which 3 links to keep |

The teacher must write. The librarian must **decide**. Those are opposite output styles, so two specialized local models beat one “do everything” model.

### Why Gemma 4 E4B for the tutor (not Qwen, not a 12B, not GPT)

**Gemma 4 E4B** is Google’s on-device Gemma 4, “effective 4B” class. It is the tutor because:

1. **The output is long prose, not JSON.** A lesson is nine sections (objectives, workshop steps, key terms, three check questions). A 3B tool model is weak at that length and at staying in Roman Urdu with English technical terms (`multimeter`, `voltage drop`, `DTC`).
2. **It has to stay grounded.** The prompt is curriculum chunks + student profile. Gemma 4 E4B is instruction-tuned for following that kind of “use only this context” teaching brief. If the chunk has no voltage, it should say so — not invent 12.6 V.
3. **Language mix.** Trainees ask in Roman Urdu. We need Latin-script Pakistani Urdu, **not** Hindi Devanagari and **not** Arabic script, with English kept for parts names. A small Qwen controller is not the right writer for that.
4. **Local, no API bill, trainee data stays on the machine.** Fine for an FYP and for a workshop lab that may not have a stable paid API.
5. **Why not larger Gemma.** A 12B-class tutor plus RAG plus a second model does not fit an 8 GB laptop. E4B is the largest Gemma 4 we could justify for quality without turning the demo into swap-thrash.
6. **Why not Qwen as the teacher.** Qwen2.5-3B is good at *following a schema*. It is not good at a 2500-token vocational lesson with Bloom objectives. Using Qwen for both would make lessons short and resources slow (the same weights would be busy teaching and searching).

**E2B vs E4B.** E4B is the quality choice for teaching. The running env may use `gemma4:e2b` when RAM is tight (E4B quantized is ~9.6 GB by itself). Same family, smaller footprint; the *reason* we picked Gemma 4 is still “efficient Google instruct model that can write a full lesson.”

### Why Qwen2.5-3B-Instruct for the resource agent (not Gemma, not 7B)

**Qwen2.5-3B-Instruct** (4-bit, ~1.9 GB) is the resource brain because:

1. **The job is tiny.** It must emit one JSON object per turn: `web_search`, `fetch_resource`, or `final`. It must not write the lesson. 3B-Instruct is sized for “follow this protocol,” not for essays.
2. **JSON, not thinking traces.** We need a clean action blob. A “thinking” model fills the reply with `<think>…</think>` and breaks the parser. Qwen2.5 **Instruct** (and later Qwen3 **Instruct-2507**) are non-thinking instruct builds.
3. **It must sit next to Gemma.** After the lesson, we still want search. A second 7B would evict Gemma or freeze the M2. 1.9–2.5 GB is the budget that is left.
4. **Apache-2.0.** Straightforward for an academic / demo product. No extra license fight for a controller that only picks URLs.
5. **Why not Gemma for resources.** Gemma 4 E4B is already the slow part (~55–70 s per lesson). Using it again to write Tavily queries would double wait time and mix “teacher voice” with “search query.” A 3B Qwen writes `4-stroke engine cycle explained for beginners` in one short call.
6. **Why not Qwen2.5-7B / 14B.** Better rankers exist; they do not fit. Our live tests also showed the 3–4B controller is **not always** better than Tavily-only (it picked Facebook on clutch slip). Extra size is not free quality.
7. **Why not MCP / OpenAI tool calling.** One search API, one fetch. Python already rewrites queries (automotive lock, skill level) before Tavily. A 3B JSON loop is enough; MCP does not add a new capability here.

**Qwen2.5-3B vs the tag in config today.** Same idea, slightly newer pin: `qwen3:4b-instruct-2507-q4_K_M` (~2.5 GB) — still a small **Instruct** Qwen, chosen because it is explicitly non-thinking and emits JSON without `<think>`. Qwen2.5-3B is the size-class we started from; Qwen3-4B-Instruct-2507 is the controller the resource agent is wired to now.

### Why not one model, and why not cloud

| Option | Why we did not use it |
| --- | --- |
| One Gemma for lesson + search | Lesson quality OK, search becomes another 60 s of Gemma; queries come out as prose |
| One Qwen2.5-3B for both | Resources OK-ish; 9-section Roman Urdu lessons are not |
| GPT-4 / Gemini as tutor | Cost, key, and the FYP brief is **local** RAG + local generate |
| Tavily with no model (Set A) | This **is** the live default now — Qwen is optional quality, not required to ship |

**Rule we kept:** Gemma never searches the web. Qwen never teaches. Tavily never writes a lesson.

---

## What Module 2 does

```
Student profile (skill, language, strengths, weaknesses)
      + topic  OR  diagnostic question  OR  follow-up
                         |
                         v
              7-stage linear tutor (LangGraph)
                         |
  1. Receive profile
  2. Classify intent (keywords, not an LLM)
  3. RAG: BTEC + NAVTTC (~3,900 chunks, top 5)
  4. Learner memory (stub)
  5. Gemma writes the lesson / diagnosis / follow-up
  6. Resource agent (after the text exists)
  7. Continuity stub
                         |
                         v
     Content  |  curriculum Sources  |  web Resources
     + follow-up chat
```

- **First lesson** and **first diagnostic:** always fetch resources.
- **Follow-up:** no web search unless the student asks for video / article / link / PDF.

Gemma does **not** translate Roman Urdu to English for Tavily. Language only changes the lesson text.

---

## Resource agent (two stacks in the demo)

| | Set A — Tavily only (live) | Set B — Qwen + Tavily |
| --- | --- | --- |
| Who writes the query | Python (strip `mein` / `kya` / `hota`, then templates) | Qwen paraphrases, Python adds automotive + skill lock |
| Rank | Tavily score | Qwen scores + Python drops fake URLs |
| Time | **10–20 s** | **55–65 s** (almost all LLM) |

Filters on both: YouTube ≥ 5k views, no Amazon/CV/LinkedIn, no fluid-dynamics/kinetics pages, no 403s.

Live default is **Tavily-only**. The demo runs both so we can show latency vs quality.

---

## Live comparison (16 Sep 2026)

1. **4-stroke (Roman Urdu, Beginner)** — Tavily 10.5 s / Qwen 63 s. Same video + article. Qwen’s PDF was a real engine note; Tavily’s was a college timetable.
2. **Starter click + multimeter (Roman Urdu)** — Tavily 20 s ranked an exam-prep page. Qwen picked Fluke voltage-drop. **Qwen better.**
3. **Clutch slip (English, Advanced)** — Tavily stayed on clutch diagnosis. Qwen went Facebook DSG + generic transmission. **Tavily better.**

**Ship Tavily-only** so students are not waiting a minute for links. Keep Qwen in the demo as the comparison. Shared bug: any `.pdf` still looks like “curriculum.”

---

## Getting started

Three processes: Ollama, Flask, Next.js.

```bash
# Models
ollama pull gemma4:e2b          # tutor (use gemma4:e4b if you have the RAM)
ollama pull qwen2.5:3b-instruct-q4_K_M    # original small controller
ollama pull qwen3:4b-instruct-2507-q4_K_M # controller pinned in resource agent config
ollama serve
```

Tutor model: `LOCAL_MODEL_NAME` in `backend/.env` (e.g. `gemma4:e2b`).  
Resource controller: `llm.model` in the resource agent config (Qwen3-4B-Instruct-2507).

```bash
# Backend (port 5000)
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
# backend/.env: MONGODB_URI, CORS_ORIGIN, TAVILY_API_KEY, LOCAL_MODEL_NAME
python app.py
```

```bash
# Frontend (port 3000)
npm install
npm run dev
```

Open [http://localhost:3000/pedagogical-demo](http://localhost:3000/pedagogical-demo).

After changing resource-agent Python or YAML, restart Flask (`use_reloader` is off).

Frontend API base: `NEXT_PUBLIC_API_URL` in production, otherwise `http://localhost:5000`.

---

## APIs

- `GET /api/pedagogical/status`
- `POST /api/pedagogical/lesson-plan` — 9-section lesson + both resource sets
- `POST /api/pedagogical/explain` — diagnostic / concept / follow-up (`is_follow_up`, `prior_context`)

---

## What we implemented

- Resources on first lesson and first diagnostic; not on follow-ups unless asked
- Follow-up answers in a scrollable chat; original lesson stays on the right
- RAG chunk cap so 9-section lessons are not cut off
- Automotive lock so “energy / clutch” does not become MIT fluid dynamics
- Drop CVs, shops, 403s, YouTube under 5k views
- Roman Urdu Tavily-only: keep English tokens, retry if empty
- Live path Tavily-only; Qwen kept for comparison, not deleted

---

# Frontend and backend

Next.js frontend plus Flask accounts, courses, RAG, tutoring and resources.
All generative inference now uses the shared **llama.cpp** server.

For setup/run, follow [the root quick-start](../README.md). From repository root:

```sh
python3 scripts/local.py --download-models
# Once this download-only command finishes:
python3 scripts/local.py
```

Sparky uses the pedagogical graph, local curriculum and learner memory. Its
completed exchanges feed the separate memory worker. The
[memory integration guide](../docs/MEMORY_INTEGRATION.md) describes the contract.

For manual startup, install `backend/requirements.txt` and `../services/learner_memory`
and configure `backend/.env` from its example. Start MongoDB, PostgreSQL with
pgvector, and llama.cpp b11429 on loopback port 8081 with one slot and the
`learner-backbone` alias. Supply verified CPU MiniLM files via
`BJ_MEMORY_EMBEDDING_CACHE`. Run `python inference_gateway.py` and `python app.py`
from `backend/`. Export the same memory settings for `bj-memory init-db` and
`bj-memory worker`. Run `npm ci` and `npm run dev` here.
`NEXT_PUBLIC_API_URL` selects the frontend API origin, defaulting to
`http://localhost:5000`.

`POST /api/login` returns a signed learner session. Use it as the bearer token
for Sparky, saved lessons, quiz submission, and language settings.
`POST /api/sparky/chat` accepts `message`, `dateKey`, and a stable `turnId`.
When a reply is awaiting translation, `POST /api/sparky/chat/<turnId>/localize`
retries localization using the saved English answer.

From `backend/`, run `python -m unittest discover -s tests` to check the tutor
graph and inference queue with faked dependencies.

`PRODUCTION-DEPLOY-NOTES.txt` is historical. Current hosted deployment also
needs access to a compatible llama.cpp server with appropriate capacity/security;
old hosted-provider assumptions no longer apply.
