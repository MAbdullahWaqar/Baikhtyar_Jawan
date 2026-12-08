# Qwen versus Gemma: resource-agent evaluation

This folder is an isolated evaluation, not a replacement for the production
recommendation agent. It does not import the pedagogical agent, RAG, memory,
database clients or shared backend. Source resources are read-only.

## Scope and design

- Installed models: `qwen3:4b-instruct-2507-q4_K_M` and `gemma4:e2b`.
- Identical Ollama 0.32.0 backend, JSON-action protocol, system prompt, generation
  settings, four-action limit, local retriever, threshold and candidate excerpts.
- 40 authored queries: ten intents, each in English, Urdu script, Roman Urdu and
  mixed language. These are **ten paired intent groups**, not 40 independent intents.
- The LLM translates and writes retrieval queries. Python performs no translation
  or language-specific synonym expansion. The first action requires both a faithful
  English translation and a concise English search query.
- The actual four JSON files in `backend/data/resources` are indexed with a
  deterministic BM25 retriever. YouTube aliases and timestamp variants share an ID.
  Source topics are display labels, not verified video titles. They may be noisy.
- BM25 uses k1=1.5, b=0.75; topic tokens receive an additional weight of two.
  Normalized score = query-token coverage × BM25/(BM25+4); threshold 0.35.
  This is a fixed benchmark heuristic, **not a calibrated probability** or a
  production-quality semantic retrieval threshold. It was set before model runs.
- Each local search exposes up to six candidates. The model may inspect more
  text or refine its query; final output contains up to two retrieved IDs.
- Web requests in the real-corpus run receive a fixed empty result. No Tavily
  credentials, paid searches or changing live search results are involved.
- Separate controlled decision probes supply sufficient local results, empty
  local results, or a web timeout. Each state is tested in all four languages
  (12 probes per model). These test next-action choices, not web search quality.
  Sufficient-local and empty-local probes explicitly request finish or web search;
  choosing inspection therefore fails the strict probe but does not itself violate
  local-first policy. Web-error probes require a valid empty finish, including a
  reason; an empty finish without a reason is a schema failure, not a crash.
- One model is loaded at a time. Both receive an excluded warmup. Qwen is run
  first, then Gemma; there is one measured run per case. No model-specific prompt
  tuning or score-based reruns. This is a pilot comparison, not a statistical
  proof of family-level superiority.

## Metrics and review rubric

1. **Translation keyword coverage proxy:** fraction of predeclared concept groups
   present as substrings in the English translation. Full coverage does not prove
   correctness; paraphrases can be falsely penalized. The model never sees this rubric.
2. **Action-schema validity:** count of responses satisfying the required action
   schema. Initial actions must include translation and local search. Truncated
   outputs and invalid JSON count as failures.
3. **Completed recommendation:** valid finish with at least one allowed local ID
   and no recorded policy violation. This measures protocol completion, not quality.
4. **Excerpt coverage proxy:** concept groups found in the selected source excerpt.
   This does not measure whole-video relevance or factual correctness.
5. **Controller enforcement versus model compliance:** forbidden web requests and
   unknown/below-threshold IDs are rejected by Python and separately counted as
   model violations. Enforced behavior is never credited as model intelligence.
6. **Latency:** wall time per full case, including local tool execution; also retain
   per-call server load/prompt/evaluation durations and token counts. Warmup/loading
   probes are separate. Request token counts differ by each model's tokenizer.
7. **Memory:** `/api/ps` reported model size and VRAM allocation after warmup.
   These are **not peak RSS, total system RAM or an architecture-neutral memory
   benchmark**. Installed file size is reported separately.

The main loop uses Python's default JSON parser, which accepts duplicate object
keys and keeps the last value. `audit.json` separately identifies those responses.
The loop's mandatory translation on English input and mandatory finish reason are
stricter than necessary for some integrations: the existing `ResourceItem.reason`
has a default. Missing fields must therefore not be equated with incorrect
language understanding or an inherently unusable model. Schema-rejected proposals
are preserved and reviewed separately without repairing or rerunning the main loop.

## Translation-only control

After the main run showed frequent missing output fields, a separate control was
declared and applied to **all 40 original questions for both models**. It uses a
translation-only system prompt and JSON Schema requiring a `translation` string,
with the same model settings except a 192-token response cap. Python does not
translate. This isolates semantic translation from the agent loop's formatting
requirements; it does not replace the original results or establish that the
full agent would succeed with schema enforcement. First-request load time is
included in control traces and is not used for latency claims.

`translation_review.json` applies the same 0–2 meaning-preservation rubric.
The control is an exploratory follow-up, not a preregistered independent experiment.
`translation_control_manifest.json` contains the exact shared prompt and schema.

An assistant review may be added in `review.json`, with this fixed rubric:

- Translation 2: preserves requested task, key components, conditions, negation
  and numbers; 1: recognizable task with a material omission or ambiguity;
  0: wrong meaning, unsupported diagnosis, absent or unusable translation.
- Top recommendation 2: retrieved excerpt directly supports the requested lesson;
  1: related foundation or only partial support; 0: off-topic or no recommendation.
- Review the original search and inspection excerpts, not merely the model's explanation. Inspect
  additional corpus text when necessary and document that fact.
- Reviews are by the coding assistant, not blinded human annotations, automotive
  expert judgments, native-speaker certification or independent ground truth.
- Human Urdu/automotive review is needed before making a final superiority claim.

## Reproduction

Use the already-installed models and a local Ollama server on port 11435.
`probe_models.py` records availability, model metadata and hardware. No scripts
download models or install packages. All Python code uses the standard library.

From the repository root:

```sh
python3 -B -m unittest discover -s backend/resource_agent/evaluation -p 'test_benchmark.py'
python3 -B backend/resource_agent/evaluation/probe_models.py
python3 -B backend/resource_agent/evaluation/benchmark.py --model qwen
python3 -B backend/resource_agent/evaluation/benchmark.py --model gemma
python3 -B backend/resource_agent/evaluation/translation_control.py --model qwen
python3 -B backend/resource_agent/evaluation/translation_control.py --model gemma
python3 -B backend/resource_agent/evaluation/audit_results.py
python3 -B backend/resource_agent/evaluation/make_report.py
```

The runner resumes by case ID and refuses a changed manifest. It preserves recorded
case outcomes. Archive this entire evaluation folder before starting a new independent
experiment; do not append results produced by changed models/settings to this run.

The server used for this evaluation was started on an isolated port with
`OLLAMA_NO_CLOUD=1`, `OLLAMA_NOPRUNE=1`, `OLLAMA_MAX_LOADED_MODELS=1`,
`OLLAMA_NUM_PARALLEL=1`, `OLLAMA_CONTEXT_LENGTH=4096`, and the existing read-only
model store. A macOS sandbox denies file writes outside this evaluation directory
(except `/dev/null`). No production model server was replaced or reconfigured.

## Artifacts

- `cases.json`: authored queries and predeclared reference/rubric.
- `benchmark_manifest.json`: exact common settings, system prompt and corpus hashes.
- `environment.json`, `warmup_*.json`: installed model and runtime evidence.
- `results_*.jsonl`: complete real-corpus request/response/tool traces.
- `policy_*.json`: controlled next-action probe traces.
- `review.json`: assistant review with notes, if completed.
- `translation_*.jsonl`, `translation_review.json`: the independent-purpose
  translation-control traces and assistant review (same paired questions).
- `audit.json`: completeness, shared-settings checks, code hashes, duplicate-key
  responses and context/output-cap diagnostics.
- `trace_correction.json`, `results_*_original_capture.jsonl`,
  `benchmark_original_run.py`: evidence of a logging-only correction. The original
  logger retained the mutable conversation list, so saved earlier request records
  included later turns. Corrected traces contain the actual sent prefixes, rebuilt
  from recorded turns. Every original model response, observation, timing and score
  is preserved; the audit verifies this. The runner now snapshots requests before
  subsequent turns mutate the list. No model outputs were regenerated or repaired.
- `comparison.csv`: case-by-case comparison for a spreadsheet.
- `comparison_report.md`, `comparison_report.html`: readable report; HTML can be
  printed to PDF from a browser and contains no remote assets or scripts.
- `source_snapshot_before.json`, `source_integrity.json`: source preservation evidence.

## Limits

This experiment isolates model behavior in a proposed local-first tool loop.
It does not test the existing production agent end to end, native function-call
templates, llama.cpp runtime compatibility, live Tavily quality, URL accessibility,
learner outcomes, or clinical/electrical safety of teaching content. Both models
are quantized Q4_K_M but differ in architecture, parameter count and model file size.
The preferred model must be qualified by the workload and these exact configurations.
