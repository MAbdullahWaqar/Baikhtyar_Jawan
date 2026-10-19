# PPT script — Pedagogical + Resource Agent

Use this while building slides. **On the slide** = short bullets. **Say this** = spoken script (~8–12 minutes). Demo at the end if time allows.

---

## Slide 1 — Title

**On the slide**
- Module 2: Pedagogical Tutor + Resource Agent
- Auto-electrician vocational tutor
- Grounded lessons + recommended learning materials

**Say this**
“This part of the FYP is Module 2. The student gets two things: a lesson from a tutor that is grounded in BTEC and NAVTTC curriculum, and three recommended resources — a video, an article, and a free PDF. I will walk through how the tutor works, how the resource agent works, and what we found when we compared two search methods.”

---

## Slide 2 — The two agents (one picture)

**On the slide**
- Pedagogical agent = the teacher (Gemma 4 E2B, local)
- Resource agent = the librarian (finds links, does not teach)
- Teacher never searches the web
- Librarian never writes the lesson

**Say this**
“We split the job on purpose. Gemma is the teacher. It writes the lesson, the diagnostic answer, and follow-up questions. It never goes on the internet. The resource agent only finds materials. It never teaches voltages or safety steps. If we mixed both jobs in one model, the lesson could copy random websites, and the links could become a long essay.”

---

## Slide 3 — What the student brings

**On the slide**
- From Module 1: skill, language, strengths, weaknesses
- This turn: topic, or a question, or a follow-up
- Skill: Beginner / Intermediate / Advanced
- Language: Roman Urdu, English, or Urdu script

**Say this**
“The tutor does not start from a blank chat. Module 1 gives a student profile. Skill level changes how we teach — simple safety for a beginner, DTC and ECU for advanced. Language only changes how Gemma writes. Important point: if the student asks in Roman Urdu, we do not translate that sentence into English before search. Search is a separate step.”

---

## Slide 4 — End-to-end pipeline (diagram)

**On the slide**
Draw 7 boxes in a straight line (no branching):

1. Receive context  
2. Classify intent  
3. Retrieve knowledge (RAG)  
4. Memory (stub)  
5. Generate with Gemma  
6. Fetch resources  
7. Continuity (stub)  

Then: Lesson | Sources | Resources + follow-up chat

**Say this**
“The whole tutor is a straight 7-stage pipeline. Same order every time. No if-this-then-that graph. Stage 5 writes the lesson. Stage 6, after the lesson is finished, looks for videos and articles. Follow-up questions usually skip stage 6 so we do not search the web on every ‘why?’.”

---

#

## Slide 5 — RAG (the grounding)

**On the slide**
- Chroma search over BTEC + NAVTTC (~3,900 passages)
- MiniLM embeddings, top 5 chunks
- Lesson → search topic · Diagnose → search question · Follow-up → topic + question
- Sources tab = curriculum. Resources tab = internet. Not the same.

**Say this**
“This is why it is a pedagogical agent, not ChatGPT with a car prompt. Before Gemma writes, we retrieve the closest curriculum passages. About thirty-nine hundred chunks. Top five go into the prompt. Voltages and safety steps should come from that context. If the curriculum does not have the number, the tutor should say so — not invent it. The Sources tab shows those curriculum hits. YouTube links are a different tab.”

---

## Slide 6 —  how Gemma teaches

**On the slide**
- Local Ollama, ~55–70 seconds for a first lesson
- Roman Urdu: Latin script, English kept for terms (multimeter, DTC…)
- Beginner: analogies, safety, step-by-step
- Intermediate: measurements, circuit tracing
- Advanced: DTC, oscilloscope, ECU

**Say this**
“Gemma runs locally. A full lesson takes about one minute. For Roman Urdu we force Latin script — Pakistani Roman Urdu — and we keep English for technical words so a trainee still learns ‘voltage drop’ and ‘starter motor’. Beginner gets analogies and tool steps. Advanced gets failure trees, not ‘what is a battery’.”

---

## Slide 7 — What Gemma actually writes

**On the slide**
**Lesson (9 sections):** Title → Objectives (Bloom) → Prerequisites → Content → Workshop steps → Key terms → 3 quick-check Qs → Summary → Next topics

**Diagnostic:** Symptom → Safety & tools → Workshop checks → Common mistakes

**Follow-up:** Answer only the new question, using the previous lesson as context

**Say this**
“A lesson is not a paragraph. It is nine fixed headings so it looks like a vocational class, including Bloom’s taxonomy in the objectives and three self-test questions. A fault uses a workshop structure: understand the symptom, stay safe, then checks. Follow-ups stay in a chat box on the left. We do not reprint the nine sections every time they ask ‘why that voltage?’.”

---

---

## Slide 8 — Resource agent: the job

**On the slide**
Return at most 3 free items:
1. Video (YouTube, 5,000+ views)
2. Article (readable page)
3. Curriculum reference (free PDF / notes — never Amazon)

Not a teacher. Not MCP. Python calls Tavily over HTTP.

**Say this**
“The resource agent is a librarian. We want one video, one article, one free reference. Not a shopping link, not someone’s CV, not a LinkedIn profile. There is no MCP here. Tavily is a normal web-search API. Python sends the query and gets links back.”

---

## Slide 9 — Two ways to search (demo)

**On the slide**
Both run in parallel on the demo. Student waits for the slower one.

**Set A — Tavily only (live default)**
- No model
- Strip Roman Urdu words, search English terms
- Rank by Tavily score
- About 10–20 seconds

**Set B — Qwen + Tavily**
- Qwen writes the search queries as JSON
- May open one webpage
- Then picks the best three
- About 55–65 seconds, mostly the model

**Say this**
“In the demo we run two librarians on the same question so we can compare. Set A is Python plus Tavily only — fast. It drops words like mein, kya, hota, and searches the English terms. Set B uses a second small model, Qwen, as a controller. Qwen does not teach. It only decides what to search and which links to keep. We did not use native tool calling or MCP. Qwen writes a JSON action, Python runs Tavily. We chose Qwen because it is a 4-bit instruct model — about two and a half gigabytes — it outputs clean JSON without thinking traces, and it still fits next to Gemma on an 8 GB machine.”

---




## Slide 10 — Live test 1 and 2 (quality)

**On the slide**
**4-stroke, Roman Urdu, Beginner**  
Tavily 10s · Qwen 63s  
Same animation video, same Pilot Institute article  
Tavily PDF = college class schedule (wrong) · Qwen PDF = real engine notes  
→ Qwen slightly better

**Starter click + multimeter, Roman Urdu**  
Tavily 20s · Qwen 54s  
Same good YouTube  
Tavily article = UPSC exam page (wrong) · Qwen = Fluke voltage-drop guide  
→ Qwen clearly better

**Say this**
“We ran live queries. On a 4-stroke question in Roman Urdu, both found the same video and article in about ten seconds versus one minute. Tavily’s PDF was a college timetable — it saw PDF and treated it as curriculum. Qwen found a real engine PDF. On starter-motor click with a multimeter, Tavily ranked an Indian engineering-exam page. Qwen opened a page and picked Fluke’s voltage-drop article, which is exactly the skill. So when the student names a tool and a fault, the model is better at choosing.”

---




