# Pedagogical Tutor + Resource Agent

This note describes **Module 2**: the pedagogical tutor and the resource recommender — how they run together, what each actually does, and how the two resource stacks compared on live queries.

Demo UI: [http://localhost:3000/pedagogical-demo](http://localhost:3000/pedagogical-demo)

---

## What these two modules do

| Module | Role | Model |
| --- | --- | --- |
| Pedagogical agent (tutor) | Writes the lesson, diagnostic Q&A, and follow-up answers, grounded in BTEC/NAVTTC curriculum | Gemma 4 E2B via Ollama |
| Resource agent (live) | Finds **one video, one article, one free curriculum reference** via Tavily + Python ranking | Tavily only (no Qwen) |
| Resource agent (comparison) | Same mix, but Qwen chooses queries / fetch / rank | Qwen3-4B-Instruct + Tavily |

Gemma is the **teacher**. It never searches the web. Language of the lesson is independent of search: Roman Urdu in the student’s question is **not** translated before the resource agent runs.

The live product path is Tavily-only. The demo also runs Qwen+Tavily in parallel so we can compare accuracy and latency. The tutor pipeline stays a **linear 7-stage** graph — no branching.

---

## End-to-end process

```
Student profile (skill, language, strengths, weaknesses)
        + lesson topic  OR  diagnostic question  OR  follow-up
                            |
                            v
              Pedagogical pipeline (always these 7 stages)
                            |
     1. receive_context
     2. classify_intent
     3. retrieve_knowledge   (Chroma RAG: BTEC + NAVTTC)
     4. request_memory       (stub hook for learner memory)
     5. generate_response    (Gemma 4 E2B)
     6. coordinate_resources (demo: Tavily-only AND Qwen+Tavily in parallel)
        ← skipped on most follow-ups
     7. maintain_continuity  (stub)
                            |
                            v
     UI: lesson/diagnosis  |  RAG sources  |  recommended resources
         + follow-up chat on the left
```

---

## Pedagogical agent (tutor)

The tutor is a **grounded vocational instructor**, not a chatbot that invents voltages. Every number, diagnostic step, and safety note is supposed to come from retrieved curriculum. If the context does not cover something, it should say so rather than guess.

Typical first-turn latency is **~55–70s** for Gemma, then the resource wall (~max of the two search stacks) on top.

### What it is given

From Module 1 (student profile) plus the current turn:

| Input | What it is used for |
| --- | --- |
| Skill level | Beginner / Intermediate / Advanced — changes *how* Gemma teaches and *how* resources are searched |
| Preferred language | Roman Urdu, English, or Urdu script — changes Gemma’s **output** only |
| Strengths / weaknesses | Injected into the prompt so the lesson leans on what they know and drills the weak area |
| Topic | Used when they ask for a full lesson (empty question box) |
| Query | Used for diagnose / explain / follow-up |
| Prior context | Last tutor answer, only on follow-ups (capped so the prompt fits) |

It does **not** receive web search results while writing. Resources are fetched **after** the lesson is already generated, and shown in a separate tab.

### The 7 stages

**1. Receive context**  
Fill defaults if Module 1 omitted something (skill → Beginner, language → Roman Urdu, a generic weakness such as multimeter usage). Sanitize the profile so later stages always see the same fields.

**2. Classify intent** (keyword rules, not an LLM)

| Condition | Intent | What Gemma writes |
| --- | --- | --- |
| `is_follow_up` is set | **follow-up** | Short answer to the new question only — does not regenerate the lesson |
| Topic filled, question empty | **lesson plan** | Full 9-section curriculum lesson |
| Fault wording (`troubleshoot`, `click`, `kharab`, `not start`, `check`, `sound`, `problem`, `fault`) | **diagnostic troubleshooting** | Symptom → safety/tools → workshop checks → mistakes |
| Anything else | **concept explanation** | Same diagnostic skeleton if it is a “why/how” question |

**3. Retrieve knowledge**  
Chroma vector search over the auto-electrician KB (BTEC + NAVTTC + curated chunks, on the order of **~3,900** passages). Embeddings: MiniLM. Top **5** chunks.

- Lesson plan → search the **topic**
- Follow-up → search **topic + new question**
- Diagnose / explain → search the **question**

Chunks are trimmed before they go into the prompt so 9-section lessons do not get cut off mid-word. The Sources tab shows which curriculum items were used; that is **not** the same as recommended YouTube/articles.

**4. Request memory**  
Hook for the learner-memory teammate. Currently a stub (empty completed topics / recurring weaknesses). The tutor still runs if memory is empty.

**5. Generate response (Gemma 4 E2B)**  
Local Ollama generate: temperature 0.3, context 4096, up to 2500 tokens, 180s timeout.

Language instruction (output only):

- **Roman Urdu** — Latin script Pakistani Urdu, English kept for terms (`alternator`, `starter motor`, `multimeter`, `voltage drop`, `DTC`). Devanagari and Arabic script are forbidden.
- **Urdu** — standard Urdu script.
- **English** — clear technical English.

Skill adaptation in the system prompt:

- **Beginner** — analogies, basic safety, step-by-step tool guidance
- **Intermediate** — component testing, measurement tables, circuit tracing
- **Advanced** — DTCs, oscilloscope, ECU, failure trees

Grounding rule: voltages and diagnostics only from retrieved context. If missing: say the detail is not in the curriculum context.

**Lesson plan (9 sections, headings required)**

1. Lesson Title  
2. Learning Objectives (Bloom verbs matched to skill)  
3. Prerequisites  
4. Lesson Content  
5. Practical Workshop Steps  
6. Key Terms (English term + explanation)  
7. Quick Check Questions (3)  
8. Summary  
9. Suggested Next Topics  

**Diagnostic / concept** structure when it is a fault:

1. Understanding the Symptom  
2. Safety & Required Tools  
3. Step-by-Step Workshop Checks  
4. Common Mistakes to Avoid  

**Follow-up:** answer only the new question, using the previous tutor output as conversation context. Do not reprint the 9-section lesson.

**6. Coordinate resources**  
After Gemma is done. See Resource agent below. Diagnostic/explain turns also append “automotive diagnostic troubleshooting how to diagnose” onto the search topic. Follow-ups **skip** this unless the student asks for videos, articles, links, PDFs, or similar (English or Roman Urdu: `video do`, `article chahiye`, `links do`, `resources`, `youtube`, `pdf`, …).

**7. Maintain continuity**  
Stub: would log the turn into learner memory. Status becomes completed.

### What the tutor does *not* do

- It does not rewrite the student’s Urdu into English for Tavily.
- It does not pick YouTube videos (that is stage 6).
- It does not use MongoDB for tutoring. (Flask still needs Atlas to *start* because of an unrelated index on import.)
- Follow-ups do not refresh resource cards unless the student asked for links. The original set stays on screen.

### Follow-up Q&A in the UI

After the first lesson or diagnostic answer, a chat box appears on the left:

- Student question and tutor answer stay **in that dialogue** and the thread **scrolls**
- The right panel keeps the original lesson/diagnosis
- Resources stay from the first turn unless a new set is actually returned

---

## Resource agent

The resource agent is **not** a teacher. Its job is to return up to three free materials: **Video**, **Article**, **Curriculum Reference** (readable PDF / lecture notes — never a shop).

The pedagogical demo runs **two stacks in parallel** for the same topic:

1. **Set A — Tavily only:** three format-targeted searches, Python ranks, one of each type.
2. **Set B — Qwen + Tavily:** Qwen JSON controller (search / optional page fetch / final pick), then the same junk filters.

The Resources tab shows both, each with its **own** latency. Wall clock is ≈ `max(Set A, Set B)`.

```text
[Tutor] Lesson plan generated in 71.4s
[ResourceAgent] Tavily-only generated in 8.2s (tavily 7.1s, 3 items: video, article, book)
[ResourceAgent] Qwen-agent generated in 82.1s (llm 70.0s, tavily 12.0s, 3 items)
[ResourceAgent] Comparison ready | tavily-only 8.2s (3 items) | qwen+tavily 82.1s (3 items)
[Tutor] Resources generated in 82.3s wall (tavily-only 8.2s / 3 items, qwen+tavily 82.1s / 3 items)
```

If the topic string does not already say automotive/vehicle, search is prefixed with `automotive vehicle workshop`.

### How the two flows differ

| | **Set A — Tavily only** | **Set B — Qwen + Tavily** |
| --- | --- | --- |
| LLM | None | Qwen3-4B-Instruct (JSON tool loop, temp 0) |
| Who writes Tavily queries | Python: strip Roman Urdu (`mein`, `kya`, `hota`…) then 3 templates | Qwen paraphrases to English, then Python adds skill + automotive lock |
| Video search | `{short} YouTube` restricted to youtube.com — **same at every skill level** | Only if Qwen puts “YouTube” in the query |
| Article / book skill cues | Beginner: append `for beginners introduction basics`. Intermediate: `intermediate practical guide with examples`. Advanced: **rewrite** to technician diagnosis (not MIT OCW) | Same Python rewrite on whatever Qwen asked; Qwen also judges “is this the right level?” |
| Ranking | Tavily retrieval score; authority/educational = 0 | Qwen relevance / authority / educational scores; invented URLs are dropped |
| Page inspect | Liveness check on the final article only | Optional fetch of **one** page (~4000 chars) |
| Typical latency | **10–20s** | **54–65s** (almost all LLM) |
| Empty set | Timeout / 0 hits (Roman Urdu used to fail; English-token strip + retry now) | Rare; leftover hits are ranked by Tavily score if JSON fails |

**Live default** is Tavily-only. The demo runs both so we can compare.

Qwen tool budget: 4 steps, 3 searches, 1 fetch. It must emit one JSON action per turn: search, fetch, or final.

### Skill level (Tavily-only)

Skill does **not** change ranking or filters. It only changes the **article and book** query strings. The video query is identical for beginner, intermediate, and advanced.

### Tavily query formulation

Earlier **Advanced** searches were rewritten as generic *“energy + graduate / MIT OCW”*. That pulled **fluid dynamics**, **chemical kinetics**, and hydrology instead of clutch/engine material.

Python now:

1. Locks every query to **automotive / vehicle / workshop**
2. Injects focus words from the student question (`clutch`, `engine`, `rpm`, `transmission`, …)
3. Treats Advanced as **experienced technician** (SAE / BTEC / workshop diagnosis), **not** generic graduate physics
4. Drops bare “energy loss” physics unless it is paired with drivetrain terms

Example after the fix: `engine RPM increase transmission energy loss automotive technician advanced diagnosis clutch`  
not: `mechanical energy loss graduate lecture university course MIT OCW YouTube`

### What gets dropped before recommendation

| Filter | Why |
| --- | --- |
| YouTube **&lt; 5,000 views** | Too obscure for a recommended video |
| Access Denied / 403 / unopenable articles | Student cannot open the page |
| Amazon, Goodreads, eBay, shop / “buy the book” | Not free learning material |
| **CV / Curriculum Vitae / LinkedIn / job profiles** | A PDF titled “Curriculum Vitae of …” is a person’s bio, not a curriculum |
| Fluid dynamics, chemical kinetics, groundwater hydrology, etc. | Off-domain for this auto-electrician tutor |
| Forum posts that only *ask* for resources | Not actual materials |

Amazon, Goodreads, LinkedIn, Indeed, Glassdoor, Naukri are also excluded at search time.

The **book** slot is only a freely readable reference (PDF lecture notes, Open Library, archive.org). Storefronts are never mapped to “Curriculum Reference”.

### Live comparison (16 Sep 2026)

Three topics, both paths in parallel. Same filters.

**1. 4-stroke cycle — Roman Urdu, Beginner**

> Engine mein 4-stroke cycle kya hota hai? Har stroke ka kya function hota hai?

| | Set A Tavily-only | Set B Qwen + Tavily |
| --- | --- | --- |
| Latency | **10.5s** (3 items) | **63.4s** (3 items) |
| Video | [4 Stroke Engine Working Animation](https://www.youtube.com/watch?v=Pu7g3uIG6Zo) | same |
| Article | [Pilot Institute — Four-Stroke Engines](https://pilotinstitute.com/four-stroke-engines) | same |
| Curriculum ref | Riverside City College **Fall 2026 class schedule** PDF (wrong) | [CEDengineering Internal Combustion Engine PDF](https://www.cedengineering.com/userfiles/Internal%20Combustion%20Engine.pdf) (better) |

Winner: **Qwen** on the book slot; video/article tied.

**2. Starter click, no crank, multimeter — Roman Urdu, Beginner**

> Starter motor sirf click karta hai lekin engine crank nahi hota. Multimeter se kaise troubleshoot karein?

| | Set A Tavily-only | Set B Qwen + Tavily |
| --- | --- | --- |
| Latency | **20.2s** (2 items, no PDF) | **54.2s** (3 items) |
| Video | [How to Test a Starter Motor with a Multimeter](https://www.youtube.com/watch?v=Jc9mmgg3tiA) | same |
| Article | **UPSC ESE exam tips** (Made Easy) — unrelated | [Fluke — starter circuit voltage drop with a multimeter](https://www.fluke.com/en-us/learn/blog/digital-multimeters/how-to-check-starter-circuit-voltage-drop-with-a-multimeter) |
| Curriculum ref | — | Riverside class schedule PDF again |

Winner: **Qwen** (article matches the actual fault + tool). Tavily ranked an exam page because it only uses retrieval score.

**3. Clutch slipping, RPM up, speed not rising — English, Advanced**

> clutch slipping engine RPM rises car speed not increasing

| | Set A Tavily-only | Set B Qwen + Tavily |
| --- | --- | --- |
| Latency | **13.1s** (2 items) | **64.4s** (3 items) |
| Video | [Car is Not Accelerating Properly](https://www.youtube.com/watch?v=DpvvMrRynJk) | Facebook DSG **automatic** clutch clip (wrong system) |
| Article | [Clutch slipping diagnosis](https://stanceauto.co.uk/clutch-slipping-causes-diagnosis-solutions) | Generic HowStuffWorks transmission signs |
| Extra | — | Wake Tech transportation catalogue (not a lesson) |

Winner: **Tavily**. Qwen over-generalized “clutch” → “transmission” and picked social/catalog pages.

### Verdict

| | Tavily-only | Qwen + Tavily |
| --- | --- | --- |
| Speed | **10–20s** | **54–64s** |
| Mix | Sometimes misses a PDF | Usually returns 3, but the 3rd is often junk |
| Query rewrite | Token strip + templates (Roman Urdu now works) | Real English paraphrase |
| Ranking | Tavily score (UPSC page, class schedule) | Can prefer Fluke over an exam page; can also pick Facebook |

**Neither path won all three.** Qwen is better when the student names a tool or a specific fault (multimeter, voltage drop). Tavily is better on latency and on this clutch diagnosis.

**For the live tutor, Tavily-only is the better default** — students should not wait a minute for links. Keep Qwen as the comparison / quality path.

Shared hole: **any `.pdf` still counts as a curriculum reference**, so college class schedules get through. Advanced Tavily **book** searches can also turn into YouTube queries because the template contains “lecture notes” and advanced treats `lecture` as a video cue.

---

## What we implemented on this path

1. Resource recommendations on the **first** lesson plan and the **first** diagnostic Q&A (video / article / free reference).
2. Stopped truncated Gemma lessons (RAG chunk cap + longer generation).
3. Follow-up Q&A with prior context; no automatic resource search on follow-ups.
4. Follow-up answers in a **scrollable chat** next to the question box.
5. Tavily queries for “energy / RPM / clutch” stay **automotive**, not MIT physics/chemistry.
6. Drop CVs, LinkedIn, shops, dead 403s, and YouTube under **5,000** views.
7. Live path is **Tavily-only**. Qwen is kept for comparison, not deleted.
8. Roman Urdu Tavily-only: strip filler tokens and retry in English if the first search is empty (4-stroke used to time out at 30s / 0 items).
9. Demo comparison (3 live topics, 16 Sep 2026): Tavily ~10–20s vs Qwen ~54–64s. Qwen won starter-motor article quality; Tavily won clutch diagnosis; both still pick junk PDFs. **Ship Tavily-only; keep Qwen for comparison.**
