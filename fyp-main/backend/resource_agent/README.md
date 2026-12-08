# Resource Recommendation Agent — Qwen, local first

This independently runnable component uses the installed
`qwen3:4b-instruct-2507-q4_K_M` model to interpret a learner query, choose tools,
inspect candidates and select resource IDs. Python executes tools and enforces
the local-first rule. It does not call the pedagogical agent, RAG, learner memory
or a database.

## Run

From the repository root, with the existing backend virtual environment:

```sh
# Start your local Ollama server separately if it is not already running.
# The model must already be installed. This component never downloads models.
backend/.venv/bin/python -B backend/resource_agent/recommend.py \
  "gari ki battery raat ko baith jati hai, current leak kaise check karun?" --trace
```

Set `TAVILY_API_KEY` in the process environment to enable the fallback. It is
optional for local-only success. No API key is stored in configuration, responses
or traces. The standalone command does not automatically load the shared backend
`.env`; the existing bridge continues to load its environment as before.

Optional component-only overrides:

```sh
export RESOURCE_AGENT_OLLAMA_HOST=http://127.0.0.1:11434
export RESOURCE_AGENT_MODEL=qwen3:4b-instruct-2507-q4_K_M
export RESOURCE_AGENT_DATA_PATHS=/absolute/path/to/data/resources
```

Multiple data paths use the OS path separator (`:` on macOS/Linux). Thresholds,
counts, budgets and timeouts are in `config/recommendation.json`. Its relative
data paths resolve against this directory, not the shell's working directory.
The inspected corpus currently lives at `backend/data/resources`, hence the
default `../data/resources`. To move it later, update the setting; do not copy or
overwrite the corpus. No index is persisted. Restart the agent to reload data.

## Curriculum first, DDGS second

Every query searches the curriculum catalogue first. The web is contacted only
when the curriculum lacks enough relevant matches, and the web provider is
[DDGS](https://pypi.org/project/ddgs/) `9.16.1` (Tavily is no longer called).
Install it with `backend/.venv/bin/pip install -r backend/resource_agent/requirements.txt`.

The catalogue is one read-only `LocalResourceIndex` built from the
`data_paths` in `config/recommendation.json`: `backend/data/resources` plus the
`content1`, `content2` and `content3/*` `…QAs.json` files (topic → YouTube URL +
transcript). The Easy/Intermediate/Advanced content files hold lesson text
without links, so they are not resources. The index loads once (~6–7 s,
~300 MB) and is shared by both paths below.

`src/agent/resource_search.py` exposes the deterministic entry point:

```python
from src.agent.resource_search import find_resources, find_resources_sync
response = await find_resources("How do I test a car relay?", limit=5,
                                language=None, resource_type="any", local_first=True)
```

1. Query preparation: tokens minus English/Roman Urdu function words; alias
   groups from `config/domain_aliases.json` (editable) count as one concept, and
   their canonical English names are appended for the English transcript index.
2. Local search: BM25 candidates, then the shared lexical score; results scoring
   `>= LOCAL_MIN_RELEVANCE` are kept. If at least `LOCAL_MIN_MATCH_COUNT` remain,
   `routing_decision` is `local_only` and no web call is made.
3. Otherwise `web_supplement` (or `web_only` when `local_first=False`): DDGS
   receives the original query unchanged.
4. URL dedupe keeps YouTube video IDs and removes tracking parameters; a URL
   found locally and on the web keeps the local copy.
5. One ranker for both sources: 70% query-concept overlap with the title + 30%
   with the snippet; ties break by provider position, then local before web.
   Web rows with zero overlap are dropped (reported in `warnings`).

The response contains `original_query`, `actual_queries`, `results`,
`routing_decision`, `routing_reason`, `providers_attempted`, `stage_elapsed_ms`,
`total_elapsed_ms`, `warnings` and `errors`. Each result has `title`, `url`,
`snippet`, `provider`, `resource_type` (webpage/video/pdf/book/unknown),
`language`, `source` (local/web) and the optional score/classification fields.
Types and language are heuristics (`heuristic:url_domain`,
`heuristic:url_extension`, `heuristic:urdu_script`, …); local titles are
curriculum topic labels, not verified video titles.

DDGS outcomes are `success`, `empty` (its "No results found" is not a failure)
or `failure` with `provider`, `code`, `message`, `retryable`, `elapsed_ms`. Engines
also answer "No results found" when they silently block scraping after bursts of
queries, so an `empty` outcome carries a warning saying it may be a soft rate
limit; it is not retried. Codes:
`timeout`, `rate_limited`, `connection_error`, `upstream_error`,
`configuration_error`, `invalid_response`, `unavailable`. There is no silent
fallback to another provider. DDGS is synchronous and runs via
`asyncio.to_thread` under `asyncio.wait_for`; after the overall deadline the
caller gets a `timeout`, but the worker thread is not killed and finishes in the
background (bounded by the HTTP timeout).

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `DDGS_BACKEND` | `auto` | `auto`, or comma-separated: brave, duckduckgo, grokipedia, mojeek, startpage, wikipedia, yahoo. Unknown/disabled names (e.g. google) are a `configuration_error`. |
| `DDGS_REGION` | `us-en` | DDGS region |
| `DDGS_HTTP_TIMEOUT_SECONDS` | `8` | Per-request timeout inside DDGS |
| `DDGS_OVERALL_DEADLINE_SECONDS` | `15` | Async deadline for one search |
| `LOCAL_MIN_RELEVANCE` | `0.25` | Minimum lexical score for a curriculum match |
| `LOCAL_MIN_MATCH_COUNT` | `3` | Curriculum matches needed to skip the web |
| `DOMAIN_ALIAS_FILE` | `config/domain_aliases.json` | Alias map path |

The bridge runs this deterministic search and the Qwen controller in parallel.
The deterministic results fill the historical `tavily_only_resources` key; the
Qwen results (whose `search_web` tool is now DDGS) fill `qwen_tavily_resources`.
If Qwen is unavailable the tutor's existing `qwen_items or tavily_items` choice
falls back to the deterministic curriculum results. The frontend panel labels
("Tavily only" / "Qwen + Tavily") are unchanged because the frontend was not
edited.

## What makes this agentic

1. Qwen translates the complete query and requests `search_local`.
2. The index returns ranked evidence and stable resource IDs.
3. Qwen chooses to inspect a candidate, refine local search, request eligible
   web fallback, or finish with a selection.
4. Python validates every action, budgets, IDs and thresholds. Web search is
   blocked before local search and whenever any qualifying local result exists.
5. Python constructs the final links, titles and source metadata from tool
   records. Qwen cannot introduce new URLs.

English, Urdu, Roman Urdu and mixed queries are passed intact to Qwen. Python
does **not** translate them. The English index uses BM25, automotive synonyms and
concept equivalents, such as potential difference/voltage drop and
earthing/grounding. Qwen supplies semantic reformulation. There is no embedding
model or Chroma dependency in this path. Follow-up searches remain scored against
the original English translation so a reformulation cannot replace learner intent.

The local corpus is a topic-to-chunk JSON mapping containing `url`, `transcript`,
`docId`, `chunkId`, `chunkIndex` and `totalChunks`. The reader also accepts lists
with `url`, `title` and `description`. Missing/malformed rows and files are skipped
with diagnostics. It retains source filenames and document/chunk references,
groups equivalent YouTube URL forms, and ranks matching chunks per video. Topic
labels are returned with `title_kind: "topic_label"` because the dataset does not
provide verified video titles. Descriptions are source excerpts, not generated
claims. Existing source files are opened read-only.

If local search is insufficient, Qwen can call Tavily. Web candidates must have
a valid public HTTP(S) URL, evidence overlapping the translated request, an
electrical-domain signal and a qualifying score. Configured educational and
automotive domains receive a modest preference among relevant results. Optional
link checks reject known inaccessible pages and private network destinations,
including redirects. No particular resource format is forced at the expense of
local-first behavior. A missing key, timeout, malformed search response or empty
search yields an empty, structured result after the controller finishes.

## Input/output and existing integration

```python
# When importing from the repository root:
from backend.resource_agent.src.agent.recommendation_agent import RecommendationAgent

agent = RecommendationAgent()
package = agent.search("How do I test a car relay?", skill_level="beginner")
result = agent.run("How do I test a car relay?", skill_level="beginner")
# result.package, result.state, result.status, result.error,
# result.total_latency_s, result.trajectory
```

`student_query` is a nonempty string of at most 2000 characters. `skill_level`
accepts beginner/intermediate/advanced; unknown values default to beginner.
The original `ResourcePackage` fields remain present. Additions include:

| Field | Meaning |
| --- | --- |
| `status` | `success`, `no_results`, or `error` |
| `translated_query` | Qwen's English interpretation |
| `web_fallback_used` | An eligible web tool request was attempted |
| `search_required` | Web search was attempted; false for local-only retrieval |
| `message`, `diagnostics` | Outcome and non-secret error/data diagnostics |
| `resources[].origin` | `local` or `web` |
| `resources[].resource_id` | ID selected from retrieved evidence |
| `resources[].description` | Stored transcript or retrieved search excerpt |
| `resources[].title_kind` | Provided title or dataset topic label |
| `resources[].source_files`, `document_refs`, `topics` | Local provenance |
| `resources[].accessibility` | Link-check result; local links are not probed |

Each resource also retains `rank`, `title`, `url`, `source`, `resource_type`,
`relevance_score`, `overall_score`, and `reason`. Scores are heuristic values in
0–1, not probabilities. Unassessed authority/educational scores stay at zero.
`reason` can be omitted by Qwen; this avoids rejecting grounded recommendations
just because an optional explanation was missing in the earlier benchmark.

The existing `ResourceAgent.run()` and `.search()` now delegate to this component,
preserving the old `AgentResult` wrapper. Its shared llama.cpp constructor argument
is retained for compatibility; the new path uses its own Qwen/Ollama settings and
does not change the shared inference client. Tests can inject a controller using
the optional `recommendation_agent` constructor parameter.

**Pedagogical integration:** following the user's explicit integration request,
`backend/resource_agent_bridge.py` now constructs and calls `RecommendationAgent`
once. The existing `query_resource_agent`, `query_resource_agent_comparison` and
LangGraph resource-coordination node reach it through their unchanged hooks.
The learner query and skill level pass through the bridge; no generic automotive
prefix is added there. The graph's existing topic construction remains unchanged.

The handoff keeps the existing `type`, `title`, `source` and `url` strings, with up
to three resources. The new results populate `qwen_tavily_resources` and therefore
the existing `recommended_resources` / `recommended_resources_qwen` fields and
Qwen resource panel. Historical `tavily_only_resources` is empty and its latency
is `None`; no independent Tavily search runs. Eligible web fallback occurs inside
the Qwen agent and appears in the same recommendation list. The old comparison
panel labels remain unchanged. Follow-ups still skip retrieval unless resources
are requested. Missing Qwen, unavailable Tavily, or initialization errors produce
empty resource lists without discarding the tutor's already-generated response.

No pedagogical reasoning, frontend, RAG, memory, data or shared model configuration
was edited. The bridge is the only authorized change outside this component.
The old `config/config.yaml` and `resource_agent_system.txt` remain legacy settings;
the new path uses `recommendation.json` and `recommendation_system.txt`.

## Test and inspect

```sh
backend/.venv/bin/python -B -m unittest discover \
  -s backend/resource_agent/tests -p 'test_*.py' -v

backend/.venv/bin/python -B backend/resource_agent/tests/verify_scope.py --integration

# Opt-in: actual installed Qwen, actual corpus, controlled empty Tavily tool.
backend/.venv/bin/python -B backend/resource_agent/tests/live_smoke.py \
  --host http://127.0.0.1:11434
```

Offline tests cover relevant local matches, semantic reformulation and synonym
matching, all language inputs, web fallback, Tavily errors, duplicate URLs,
malformed entries, no results from either source, and forbidden web calls when
local evidence qualifies. Additional tests cover fabricated IDs, malformed JSON,
tool budgets, source-file preservation, the old facade contract, off-topic queries,
Qwen failures and web filtering. The language wiring tests use a scripted model;
the explicit smoke test uses real Qwen and records traces in
`tests/live_smoke_results.json`. Neither test suite calls live paid Tavily search.

The implementation uses existing backend dependencies only. All implementation,
tests, fixtures, results and runtime files stay under `backend/resource_agent/`.
The explicitly authorized pedagogical integration also changes
`backend/resource_agent_bridge.py`.
The outside-component baseline is `tests/scope_snapshot.json`; it contains hashes,
not file contents. Historical model comparison files under `evaluation/` remain
unchanged and describe that earlier experiment, not this implementation.

The integration tests call the real pedagogical hook functions and LangGraph
resource-coordination node through the real bridge and recommendation controller,
with scripted Qwen responses and fake Tavily. RAG construction is blocked, and no
teaching-model or database calls occur. See [integration validation](tests/INTEGRATION_VALIDATION.md).

## Limits and validation

Translation can still mishandle numbers, negation and Roman Urdu idioms. JSON
schema constraints validate output shape, not meaning. Retrieval quality depends
on noisy topic labels and transcripts; thresholds need calibration using
supervisor-reviewed queries. The LLM receives skill level but the corpus has no
verified skill-level annotations. No universal accuracy claim is made.

Local matches need no internet or Tavily key, but require a running local Qwen
server. Missing Qwen produces a structured `error`, rather than silently invoking
an unrelated model or web search. Local resource links are not network-verified;
web checks can reject bot-blocked pages that a browser could open. Exhausted
controller budgets or invalid output yield an error, with no fabricated result.
The live smoke test is a small operational check, not an independent relevance
evaluation or an end-to-end Tavily connectivity test.

API references used for the adapter:
[Ollama chat](https://docs.ollama.com/api/chat),
[Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs),
[Tavily Search](https://docs.tavily.com/documentation/api-reference/endpoint/search).
