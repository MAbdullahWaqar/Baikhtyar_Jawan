# Resource Agent — how it works and where the code is

This is **Uswa’s Module 2 piece**: recommend **one video, one article, one free curriculum PDF** for the auto-electrician tutor.

It is **not** the teacher. Gemma (pedagogical agent) writes the lesson. This agent only finds links.

Teammates: you can read this file and change search/filters **without** rewriting LangGraph. The tutor graph stays a linear 7-stage pipeline. Stage 6 is only a hook that calls into this package.

---

## What you get back

Always a list of 0–3 dicts:

```json
{ "type": "Video" | "Article" | "Curriculum Reference", "title": "...", "source": "...", "url": "https://..." }
```

`type` is mapped from internal labels: `video` → Video, `article` → Article, `book` → Curriculum Reference.

---

## How it is called (do not skip this)

```
Student lesson / diagnostic (Gemma already finished)
        |
        v
pedagogical_langgraph.py   node_coordinate_resources  (stage 6)
        |
        |  skips on follow-up unless student asked for video/link/pdf
        v
pedagogical_agent.py       query_resource_agent_comparison(topic, skill)
        |
        v
resource_agent_bridge.py   fetch_resource_comparison()
        |  prefixes "automotive vehicle workshop" if missing
        |  runs BOTH stacks in parallel (ThreadPoolExecutor)
        |
        +-- ResourceAgent.search_tavily_only()   → Set A
        +-- ResourceAgent.run()                  → Set B (Qwen JSON loop)
        |
        v
app.py  returns recommended_resources_tavily / _qwen + latencies
        |
        v
app/pedagogical-demo/page.tsx   Resources tab (sky = A, amber = B)
```

**Live product path:** Tavily-only.  
**Demo:** both, so we can compare speed vs quality.

`ResourceAgent.search()` still points at Tavily-only (`run()` is commented, **not deleted**). The demo does **not** use `search()`; the bridge calls `search_tavily_only` and `run` itself.

Follow-ups: `user_asked_for_resources()` in `pedagogical_agent.py`. If false, stage 6 returns empty lists and the UI keeps the old cards.

---

## Folder map

Everything under `backend/` unless noted.

| Path | What it is |
| --- | --- |
| `resource_agent_bridge.py` | **Only file the tutor should import.** Builds the agent once, maps packages → UI cards, runs the A vs B comparison. |
| `resource_agent/` | The agent package (own config, prompts, tools). |
| `resource_agent/config/config.yaml` | Qwen model tag, Tavily depth/timeout, YouTube min views (5000), excluded domains, step budgets. |
| `resource_agent/prompts/resource_agent_system.txt` | Qwen’s job description + JSON protocol. Not used by Tavily-only. |
| `resource_agent/src/agent/resource_agent.py` | **Main brain.** Query rewrite, both search modes, filters, ranking. |
| `resource_agent/src/agent/state.py` | Candidates, search/fetch counts, latencies. |
| `resource_agent/src/models/schemas.py` | JSON parse for `web_search` / `fetch_resource` / `final`; resource package shape. |
| `resource_agent/src/llm/ollama_client.py` | Local Ollama `/api/chat` (Qwen). `format: json`. No MCP, no native tools array. |
| `resource_agent/src/tools/tavily_tool.py` | `POST https://api.tavily.com/search`. Key from env `TAVILY_API_KEY`. |
| `resource_agent/src/tools/web_fetcher.py` | Download one page / YouTube view count / “can the student open this?” |
| `resource_agent/src/utils/config.py` | Load YAML + env (`TAVILY_API_KEY`, `DEBUG`, `OLLAMA_HOST`). |
| `resource_agent/src/utils/url_utils.py` | Normalize/dedupe URLs. |
| `resource_agent/src/utils/youtube_views.py` | Parse view counts from a watch page. |
| `pedagogical_agent.py` | Hook: `query_resource_agent_comparison`, `user_asked_for_resources`. |
| `pedagogical_langgraph.py` | Stage 6: when to call, diagnostic suffix on the topic, puts both sets on state. |
| `app.py` | `/api/pedagogical/lesson-plan` and `/explain` JSON fields for the UI. |
| `app/pedagogical-demo/page.tsx` | `ResourceSetPanel` — two columns + clocks. |

Secret: `TAVILY_API_KEY` in `backend/.env` (never commit that file).

---

## The two stacks (same filters, different query + rank)

### Set A — Tavily only (live)

**Code:** `ResourceAgent.search_tavily_only` in `resource_agent.py`

1. `_english_search_topic` — keep `[A-Za-z0-9-]+`, drop Roman Urdu (`mein`, `kya`, `hota`, `hai`, …).
2. Three parallel Tavily calls (`_tavily_format_search`):
   - `{short} YouTube` with `include_domains` = youtube.com (**video query ignores skill level**)
   - article string through `formulate_tavily_query` (skill + automotive lock)
   - PDF/manual string through the same
3. If **0 hits**, retry with a short English topic.
4. Drop junk (views, shops, CVs, off-domain, 403s).
5. Rank by **Tavily score**. Keep one per type (`_one_per_category`).

No Qwen. No `fetch_resource` loop. Typical **10–20 s**.

Skill only changes **article/book** suffixes (`apply_skill_level_to_query`): beginner appends intro words; advanced **rewrites** to technician diagnosis (not MIT OCW).

### Set B — Qwen + Tavily (comparison)

**Code:** `ResourceAgent.run` in `resource_agent.py`  
**Prompt:** `prompts/resource_agent_system.txt`  
**Model:** `config.yaml` → `qwen3:4b-instruct-2507-q4_K_M` (small Instruct; JSON, no `<think>`)

Loop, max **4 steps / 3 searches / 1 fetch**:

1. Qwen emits one JSON action.
2. `parse_action` in `schemas.py`.
3. `web_search` → Python **rewrites** queries with `formulate_tavily_query`, then Tavily.
4. `fetch_resource` → `web_fetcher.py` (URL must already be a search hit).
5. `final` → `_finalize`: drop invented URLs, fix types, backfill missing video/article/book.

If JSON is truncated: `_recover_final`. If nothing usable: `_salvage` (rank leftover hits by Tavily score). Typical **55–65 s**, mostly Ollama.

This is **prompted JSON**, not MCP and not Ollama native `tools:`. Python holds the API key and is the only process that calls Tavily.

---

## Query lock (why we don’t get chemistry/fluids)

All in `resource_agent.py` (top of file + `formulate_tavily_query`):

| Function | Does |
| --- | --- |
| `formulate_tavily_query` | skill + automotive + student focus words |
| `_anchor_automotive` | ensure clutch/engine/vehicle/workshop language |
| `_inject_student_focus` | keep clutch, rpm, starter, … from the question |
| `_rewrite_advanced_query` | technician / SAE-BTEC, strip “what is / MIT OCW” |
| `_deemphasize_abstract_energy` | bare “energy” → pair with drivetrain |
| `_english_search_topic` | Roman Urdu strip for Set A |

Bridge also prefixes `automotive vehicle workshop` if those words are missing.  
LangGraph adds `automotive diagnostic troubleshooting how to diagnose` on diagnose/explain intents.

---

## Checks (what gets kept vs dropped)

All of these live in `resource_agent/src/agent/resource_agent.py` unless noted. **Set A and Set B run the same candidate drops** after Tavily returns. Set B also re-applies them in `_finalize` / `_level_pool` so Qwen cannot sneak a rejected URL back in. The bridge repeats shop + CV as a last gate before the UI.

Order after search (both stacks):

1. YouTube view count  
2. Help-seeking posts  
3. Shop / buy pages  
4. CV / LinkedIn / job profiles  
5. Off-domain academic  
6. Unopenable articles (HTTP probe)  
7. Type must be video / article / book  
8. One of each type  
9. Link still reachable (`_ensure_reachable`)  
10. Bridge: must have title+url; shop and CV again  

Before that, Tavily itself never even *sees* some hosts (`exclude_domains` in `config.yaml`): amazon, goodreads, linkedin, indeed, glassdoor, naukri, ebay, walmart.

---

### 1. YouTube views — `_drop_low_view_videos` / `_is_low_view_video`

**Why:** Do not recommend a near-zero-view upload.  
**Threshold:** `fetcher.min_youtube_views` in `config.yaml` = **5000**.  
**How:** If the URL is YouTube, resolve `view_count` from the snippet first, else fetch the watch page (`youtube_views.py` + `web_fetcher.get_youtube_views`).  
**Fail:** `view_count` is known **and** `< 5000`.  
**Pass / skip:** Not YouTube; views unknown (`None` is *not* dropped — we only drop when we *know* it is low).  
**Lenient:** YouTube 401/403 from our bot is ignored (`is_lenient_media_url`) — students can still open the video in a browser.

---

### 2. Help-seeking — `is_help_seeking`

**Why:** A Reddit post “looking for a book” is not a learning resource.  
**Looks at:** title + snippet (not URL).  
**Fail if** any marker appears, e.g. `looking for`, `can anyone recommend`, `where can i find`, `need a textbook`, `suggest a book`.  
Code: `_HELP_SEEKING_MARKERS`.

---

### 3. Shop / buy page — `is_shop_or_buy_page`

**Why:** Students need free watch/read material, not a checkout page.  
**Fail if** host matches Amazon, amzn.to, eBay, Walmart, Goodreads, Barnes & Noble, AbeBooks, Bookshop, O’Reilly, Pearson, Google Play Books, etc. (`_SHOP_HOST_MARKERS`), **or** title/snippet has `buy now`, `add to cart`, `books to buy`, `best books`, … (`_BUY_TITLE_MARKERS`).  
Those URLs are classified as `shop` and never become Video/Article/Book.

---

### 4. People profile / CV — `is_people_profile_or_cv`

**Why:** A PDF titled “Curriculum Vitae of …” was being mapped as a curriculum *reference*.  
**Fail if:**

- Host is LinkedIn, Indeed, Glassdoor, Naukri, Rozee, ResearchGate profile, academia.edu, …  
- URL path looks like `/cv.pdf`, `/resume/`, `/curriculum-vitae`  
- Title/snippet has `curriculum vitae`, `cv of`, `resume`, `faculty profile`, `linkedin`  

---

### 5. Off-domain academic — `is_off_domain_academic`

**Why:** Queries with “energy” used to return fluid dynamics, chemical kinetics, hydrology.  
**Looks at:** url + title + snippet, lowercased.  
**Pass immediately** if automotive words are present: clutch, transmission, gearbox, vehicle, workshop, car engine, … (`_KEEP_IF_AUTOMOTIVE`).  
**Fail if** (and not kept): groundwater, hydrology, chemical kinetics, Navier–Stokes, CFD, quantum, organic chemistry, stoichiometry, climate change, etc. (`_OFF_DOMAIN_MARKERS`).

This is a **page** check, not a query check. Query rewrite (`formulate_tavily_query`) is separate so Tavily is less likely to fetch these in the first place.

---

### 6. Unopenable article — `_drop_unopenable_articles` / `_is_unopenable_fetch_error`

**Why:** Do not recommend Access Denied / 403 pages (e.g. AutoZone/Akamai).  
**Runs when:** `fetcher.verify_links` is true (default).  
**What is probed:** up to 8 **article** URLs that are not “lenient media” (YouTube/book hosts). Videos/PDFs are not killed for bot 403.  
**Fail if** HEAD/GET reports: `access_denied_page`, `blocked_or_paywall`, HTTP 401, 403, 404, 410, 451.  
**Also** in Set B: if `fetch_resource` already failed with those errors, `_finalize` will not keep that URL.

---

### 7. Category check — `classify_category`

Maps a real URL to `video` | `book` | `article` | `shop` | `profile`.

| Rule (order matters) | Result |
| --- | --- |
| Shop check true | `shop` (dropped) |
| CV/profile check true | `profile` (dropped) |
| youtube.com / youtu.be / vimeo / declared video | `video` |
| `.pdf`, Open Library, archive.org/details, Google Books, MIT OCW, declared book | `book` |
| else | `article` |

Only `video`, `article`, `book` may enter the final three (`CATEGORY_ORDER`).  
**Hole:** `.pdf` ⇒ book, so a **class schedule PDF** still passes this check.

---

### 8. Mix / one per type — `_one_per_category` / `_balance_order`

Keep at most **one** video, **one** article, **one** book. Best score first inside each bucket. Never three YouTube links.

---

### 9. Reachable link — `_ensure_reachable`

After ranking, probe remaining article URLs again. If dead, try the next candidate of the same type. YouTube is not discarded for bot-block.

---

### 10. Seen-URL only (Set B / Qwen) — `_finalize`

Qwen may only keep URLs that appeared in Tavily results (`state.candidates`). Invented links are dropped. Duplicates dropped. Then missing types are **backfilled** from leftover candidates (`_backfill_missing_categories`).

---

### 11. Fetch-seen-URL only (Set B) — `_handle_fetch`

`fetch_resource` is refused unless that URL is already a candidate. Budget: **1** fetch.

---

### 12. Wrong level (backfill only) — `is_wrong_level`

**Not** applied as a blanket filter on Set A ranking. Used when auto-filling a missing type for Qwen so we do not insert a “for beginners / in 5 minutes” page for an **advanced** student, or a “graduate / PhD / derivation” page for a **beginner**. Intermediate: no-op.

---

### 13. Bridge last gate — `_to_handoff_item` in `resource_agent_bridge.py`

Drop if title or URL empty. Drop if shop or CV (same helpers). Then bucket by UI type so the React tab still gets at most one Video / Article / Curriculum Reference.

---

### What is *not* a hard fail

| Situation | Behaviour |
| --- | --- |
| YouTube views unknown | Keep |
| YouTube/PDF 403 to our crawler | Keep (`is_lenient_media_url`) |
| No PDF found | Return 2 items (video + article) — allowed |
| UPSC exam page, college timetable | **No dedicated check** — can still pass if it is not shop/CV/off-domain science |

---

### Config knobs for these checks

| Check | Where |
| --- | --- |
| Min views | `config.yaml` → `fetcher.min_youtube_views` |
| Turn off article probe | `fetcher.verify_links` |
| Never even search these hosts | `tavily.exclude_domains` |
| Marker lists | top of `resource_agent.py` (`_SHOP_HOST_MARKERS`, `_OFF_DOMAIN_MARKERS`, …) |

---

## Restore Qwen as the live `search()` path

In `resource_agent.py` → `ResourceAgent.search()`:

- Uncomment the `self.run(...)` block.
- Comment out `search_tavily_only(...)`.

Do **not** delete `run()`. Restart Flask (`use_reloader` is off).

The **demo comparison** already calls `run()` from the bridge; you do not need that uncomment to see Set B on the pedagogical demo.

---

## Frontend (teammate touching UI)

`app/pedagogical-demo/page.tsx`

- `applyResourceComparison` reads `recommended_resources_tavily` / `_qwen` and `resource_latency_*_s`.
- `ResourceSetPanel`: Set A sky, Set B amber, clock = that path’s seconds.

API fields are added in `backend/app.py` pedagogical routes. Do not rename them without changing the page.

---

## If you need to change X, edit Y

| You want to… | Edit |
| --- | --- |
| Min YouTube views / blocked domains / Qwen tag / Tavily timeout | `resource_agent/config/config.yaml` |
| How Qwen is told to behave | `resource_agent/prompts/resource_agent_system.txt` |
| Roman Urdu → English tokens | `_english_search_topic`, `_ROMAN_URDU_STOP` |
| Automotive / advanced rewrite | `formulate_tavily_query` and helpers at top of `resource_agent.py` |
| Tavily HTTP | `src/tools/tavily_tool.py` |
| Page fetch / view counts | `web_fetcher.py`, `youtube_views.py` |
| When follow-ups search | `user_asked_for_resources` + `node_coordinate_resources` |
| Card shape for the React tab | `package_to_handoff` in `resource_agent_bridge.py` |
| Parallel A+B | `fetch_resource_comparison` in the bridge |

**Do not** put Tavily calls inside `pedagogical_langgraph.py`. Keep stage 6 as a hook.

---

## Mental model for a viva / teammate

- **Gemma** = teacher (lessons, diagnostics, **follow-ups too**).
- **Tavily** = web search API (Python POST).
- **Qwen** = optional small instruct model that only outputs JSON actions. It is a chatbot we **use as a librarian**, not a second tutor.
- **No MCP.** Python is the middleware.

Live: Tavily-only (fast). Demo: Tavily-only **and** Qwen+Tavily so you can see the difference.
