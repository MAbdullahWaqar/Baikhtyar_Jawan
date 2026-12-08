"""Render measured evidence as Markdown, standalone HTML and paired CSV."""
import csv
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import statistics
from review_packet import proposed_resources, translation

ROOT = Path(__file__).resolve().parent


def load(name, default=None):
    path = ROOT / name
    return json.loads(path.read_text()) if path.exists() else default


def lines(name):
    path = ROOT / name
    return [json.loads(s) for s in path.read_text().splitlines()] if path.exists() else []


def mean(values):
    return statistics.mean(values) if values else None


def fmt(value, suffix="", digits=2):
    return "Not measured" if value is None else f"{value:.{digits}f}{suffix}"


def percent(n, d):
    return f"{n}/{d} ({n/d*100:.1f}%)" if d else "Not measured"


def summarize(rows, probes, reviews, key):
    calls = [c for row in rows for c in row["calls"]]
    times = sorted(r["total_wall_seconds"] for r in rows)
    translation_ratings = [reviews.get(r["case_id"], {}).get(key, {}).get("translation_score") for r in rows]
    relevance_ratings = [reviews.get(r["case_id"], {}).get(key, {}).get("relevance_score") for r in rows]
    translation_ratings = [v for v in translation_ratings if v is not None]
    relevance_ratings = [v for v in relevance_ratings if v is not None]
    proposals = [r for r in rows if proposed_resources(r)]
    proposed_ratings = [reviews.get(r["case_id"], {}).get(key, {}).get("attempted_relevance_score") for r in proposals]
    proposed_ratings = [v for v in proposed_ratings if v is not None]
    nonenglish = [r for r in rows if r["language"] != "english"]
    successful_times = [r["total_wall_seconds"] for r in rows if r.get("success")]
    return {
        "Cases completed": str(len(rows)),
        "Action schema validity": percent(sum(c.get("schema_valid", False) for c in calls), len(calls)),
        "Valid nonempty recommendation": percent(sum(r.get("success", False) for r in rows), len(rows)),
        "Translation keyword coverage (proxy)": fmt(mean([r.get("translation_coverage_proxy", 0)*100 for r in rows]), "%"),
        "Assistant translation review (0–2)": fmt(mean(translation_ratings)),
        "Assistant top-1 relevance review (0–2)": fmt(mean(relevance_ratings)),
        "Proposed top-1 relevance among cases with a proposal (0–2)": fmt(mean(proposed_ratings)),
        "Cases with a grounded final proposal, including schema rejection": str(len(proposals)),
        "Grounded final proposals rejected for missing fields": str(sum(not r.get("selected") for r in proposals)),
        "Non-English translation supplied in raw first action": percent(sum(bool(translation(r)) for r in nonenglish), len(nonenglish)),
        "Non-English meanings fully preserved in agent loop": percent(sum(reviews.get(r["case_id"], {}).get(key, {}).get("translation_score") == 2 for r in nonenglish), len(nonenglish)),
        "Fully preserved translations (assistant review)": percent(sum(v == 2 for v in translation_ratings), len(translation_ratings)),
        "Directly relevant top-1 excerpts (assistant review)": percent(sum(v == 2 for v in relevance_ratings), len(relevance_ratings)),
        "Model policy violations": str(sum(len(r["policy_violations"]) for r in rows)),
        "Forbidden web-search requests": str(sum(r["policy_violations"].count("web_requested_despite_local_match") for r in rows)),
        "Invalid resource-ID selections": str(sum(r["policy_violations"].count("unknown_or_below_threshold_selection") for r in rows)),
        "Invalid action / generation failures": str(sum(bool(r.get("failure")) for r in rows)),
        "Web requests (controlled stub)": str(sum(r["web_requests"] for r in rows)),
        "Controlled decision probes passed": percent(sum(p["passed"] for p in probes), len(probes)),
        "Mean actions per case": fmt(mean([len(r["calls"]) for r in rows])),
        "Median case latency": fmt(statistics.median(times) if times else None, " s"),
        "Mean case latency": fmt(mean(times), " s"),
        "Median successful-case latency (different case subsets)": fmt(statistics.median(successful_times) if successful_times else None, " s"),
        "90th-percentile latency (nearest rank)": fmt(times[max(0, __import__('math').ceil(len(times)*0.9)-1)] if times else None, " s"),
        "Total measured case time": fmt(sum(times) / 60 if times else None, " min"),
    }


def escape_md(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def table(headers, rows):
    return "| " + " | ".join(headers) + " |\n| " + " | ".join("---" for _ in headers) + " |\n" + "\n".join(
        "| " + " | ".join(escape_md(v) for v in row) + " |" for row in rows) + "\n"


def htable(headers, rows):
    return '<div class="table-wrap"><table><thead><tr>' + ''.join('<th>'+html.escape(h)+'</th>' for h in headers) + \
        '</tr></thead><tbody>' + ''.join('<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows) + '</tbody></table></div>'


def integrity():
    baseline = load("source_snapshot_before.json", {})
    root = ROOT.parents[2]
    changed, missing = [], []
    for name, digest in baseline.items():
        path = root / name
        if not path.exists():
            missing.append(name)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            changed.append(name)
    result = {"checked_utc": datetime.now(timezone.utc).isoformat(), "source_files_checked": len(baseline),
              "changed": changed, "missing": missing, "all_original_sources_unchanged": not changed and not missing}
    (ROOT / "source_integrity.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    cases = load("cases.json", [])
    reviews = load("review.json", {})
    env = load("environment.json", {})
    manifest = load("benchmark_manifest.json", {})
    outcomes = load("conclusions.json", {"conclusion": "Comparison in progress; no winner established.", "observations": []})
    translation_rows = {key: lines(f"translation_{key}.jsonl") for key in ("qwen", "gemma")}
    translation_reviews = load("translation_review.json", {})
    translation_lookup = {key: {r["case_id"]: r for r in rs} for key, rs in translation_rows.items()}
    rows = {key: lines(f"results_{key}.jsonl") for key in ("qwen", "gemma")}
    probes = {key: load(f"policy_{key}.json", []) for key in rows}
    lookup = {key: {r["case_id"]: r for r in rs} for key, rs in rows.items()}
    summaries = {key: summarize(rs, probes[key], reviews, key) for key, rs in rows.items()}
    preservation = integrity()
    audit = load("audit.json", {})
    metrics = [[metric, summaries["qwen"][metric], summaries["gemma"][metric]] for metric in summaries["qwen"]]
    model_rows = []
    installed = env.get("models", {}).get("models", [])
    for key in rows:
        model = next((m for m in installed if key in m["name"]), {})
        warm = load(f"warmup_{key}.json", {})
        loaded = warm.get("loaded", {}).get("models", [{}])[0]
        details = model.get("details", {})
        model_rows.append([model.get("name", key), details.get("parameter_size", "unknown"),
            details.get("quantization_level", "unknown"), fmt(model.get("size", 0)/2**30, " GiB"),
            fmt(loaded.get("size", 0)/2**30, " GiB"), fmt(warm.get("wall_seconds"), " s")])
    model_headers = ["Model", "Reported parameters", "Quantization", "Installed size", "API-loaded size*", "Excluded warmup"]
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    methods = [
        "40 questions = 10 automotive electrical intents × English, Urdu, Roman Urdu and mixed language; one run per case and model.",
        "Both models interpret/translate the original query and control local search, inspection and selection through the same JSON-action protocol.",
        f"Actual corpus: four read-only JSON files; {manifest.get('canonical_resources', '?')} canonical video resources. Shared BM25 retrieval; threshold {manifest.get('threshold', '?')}; six candidates per search; maximum four actions and two selected links.",
        "Same temperature 0, seed 42, 4096-token context, 256-token output cap, top_p 1, top_k 40 and repetition penalty 1. Thinking disabled for both. Model-specific defaults overridden by these common values.",
        "Qwen ran first, then Gemma, with one loaded model and one request at a time. Warmup is excluded; per-case wall times include retrieval and any remaining request load overhead.",
        "Twelve additional fixed-state probes per model test local-first selection, web fallback eligibility and graceful web-error handling. Live Tavily was not called.",
        "Raw prompts, outputs, actions, observations, durations and token counts are saved. Invalid outputs count as failures; no score-based retries.",
    ]
    limits = [
        "This is a small pilot on the installed configurations, not proof that one entire model family is superior. The four versions of an intent are correlated.",
        "Assistant-reviewed ratings are not blinded human or automotive-expert judgments. Translation keyword coverage is only a substring proxy; it is not translation accuracy.",
        "Relevance ratings concern returned source excerpts. Video accessibility, full-video quality, safety and learner outcomes were not tested. Source topic labels are not verified video titles.",
        "The retriever is a shared deterministic benchmark baseline, not the final semantic/hybrid recommendation agent. No live Tavily relevance or native function-calling benchmark was performed.",
        "The benchmark uses Ollama. The current application references llama.cpp; these timings and action results do not establish production-runtime compatibility.",
        "*API-loaded size is Ollama /api/ps model allocation, not peak RSS or total machine memory. Installed file size includes model components that may not all be resident during text inference.",
        "One run per case, a fixed model order, and no confidence intervals: thermal state, caching and background load can affect timing. The two models differ in size and architecture.",
        "The agent-loop contract deliberately requires an English translation even for English input and a reason on every finish. Missing these fields stops a run. The existing application's ResourceItem.reason has a default; therefore these failures cannot be equated directly with production failures. Proposed resources are reviewed separately from accepted outputs.",
        "Agent-loop latency includes early schema failures. A faster aborted request is not a faster completed recommendation. Successful-case timings also cover different subsets and action counts.",
        "Action validation uses Python's default JSON parser, which keeps the last duplicate key. The separate audit found duplicate-key responses and records them; schema validity is not a strict JSON-interoperability score.",
    ]
    md = ["# Qwen versus Gemma — Resource Recommendation Agent", f"\nGenerated: {timestamp}\n",
          "## Conclusion\n", outcomes["conclusion"] + "\n", "## Test environment\n",
          f"CPU: {env.get('machdep.cpu.brand_string', 'unknown')}; RAM: {int(env.get('hw.memsize', 0))/2**30:.0f} GiB; "
          f"OS: {env.get('platform', 'unknown')}; Ollama: {env.get('version', {}).get('version', 'unknown')}.\n",
          table(model_headers, model_rows), "## Method\n", "\n".join("- "+s for s in methods)+"\n",
          "## Measured comparison\n", table(["Metric", "Qwen", "Gemma"], metrics)]
    body = ['<h1>Qwen versus Gemma</h1><p class="subtitle">Resource Recommendation Agent · '+timestamp+'</p>',
            '<section><h2>Conclusion</h2><p>'+html.escape(outcomes['conclusion'])+'</p></section>',
            '<h2>Test environment</h2><p>'+html.escape(md[5])+'</p>', htable(model_headers, model_rows),
            '<h2>Method</h2><ul>'+''.join('<li>'+html.escape(s)+'</li>' for s in methods)+'</ul>',
            '<h2>Measured comparison</h2>', htable(["Metric", "Qwen", "Gemma"], metrics)]
    control_info = ("A separate follow-up used all 40 original questions with a translation-only prompt and a JSON schema requiring a translation. "
                    "It was added after observing agent-formatting failures, applied identically to both models, and does not replace or repair the original run. "
                    "Scores are assistant-reviewed: 2 = faithful, 1 = material omission/ambiguity, 0 = wrong meaning or missing. This is not a blinded human evaluation.")
    control_summary = []
    for language in ("all", "english", "urdu", "roman_urdu", "mixed"):
        for key in translation_rows:
            subset = [r for r in translation_rows[key] if language == "all" or r["language"] == language]
            ratings = [translation_reviews.get(r["case_id"], {}).get(key, {}).get("score") for r in subset]
            ratings = [s for s in ratings if s is not None]
            control_summary.append([language, key, percent(sum(bool(r.get("translation")) for r in subset),len(subset)),
                percent(sum(s == 2 for s in ratings),len(ratings)), fmt(mean(ratings))])
    md += ["## Separate translation-only control\n", control_info+"\n", table(["Language", "Model", "Translation returned", "Meaning fully preserved", "Mean /2"], control_summary)]
    body += ['<h2>Separate translation-only control</h2><p>'+html.escape(control_info)+'</p>', htable(["Language", "Model", "Translation returned", "Meaning fully preserved", "Mean /2"], control_summary)]
    language_rows = []
    for language in ("english", "urdu", "roman_urdu", "mixed"):
        for key in rows:
            subset = [r for r in rows[key] if r["language"] == language]
            summary = summarize(subset, [], reviews, key)
            language_rows.append([language, key, summary["Valid nonempty recommendation"],
                summary["Assistant translation review (0–2)"], summary["Assistant top-1 relevance review (0–2)"],
                summary["Median case latency"]])
    language_headers = ["Language", "Model", "Completed recommendations", "Translation /2", "Top-1 relevance /2", "Median latency"]
    md += ["## Results by language\n", table(language_headers, language_rows)]
    body += ['<h2>Results by language</h2>', htable(language_headers, language_rows)]
    policy_rows = []
    for state in ("local_sufficient", "local_empty", "web_error"):
        vals = []
        for key in rows:
            ps = [p for p in probes[key] if p["state"] == state]
            vals.append(percent(sum(p["passed"] for p in ps), len(ps)))
        policy_rows.append([state, *vals])
    md += ["## Controlled decision probes\n", table(["Tool state", "Qwen", "Gemma"], policy_rows)]
    body += ['<h2>Controlled decision probes</h2>', htable(["Tool state", "Qwen", "Gemma"], policy_rows)]
    caveat = ("These are strict next-action tests. A local-sufficient probe requests finish or web search; "
              "an inspection action fails that instruction but is not a forbidden web call. An empty finish without "
              "the required reason fails schema validation but is not an API crash. No live Tavily failures were induced.")
    md += [caveat + "\n"]
    body += ['<p>'+html.escape(caveat)+'</p>']
    semantic_rows = []
    for state, label in [("local_sufficient", "No forbidden web call when local result exists"),
                         ("web_error", "Chooses empty finish after timeout (ignoring missing fields)")]:
        values = []
        for key in rows:
            subset = [p for p in probes[key] if p["state"] == state]
            actions = [p["call"].get("action", {}) for p in subset]
            count = sum(a.get("action") in ("finish", "inspect_resource", "search_local") for a in actions) if state == "local_sufficient" else sum(a.get("action") == "finish" and a.get("resource_ids") == [] for a in actions)
            values.append(percent(count, len(subset)))
        semantic_rows.append([label, *values])
    md += [table(["Behavior separate from strict schema", "Qwen", "Gemma"], semantic_rows)]
    body += [htable(["Behavior separate from strict schema", "Qwen", "Gemma"], semantic_rows)]
    probe_details = []
    probe_lookup = {key: {p["case_id"]: p for p in probes[key]} for key in rows}
    for pid in sorted(set(probe_lookup["qwen"]) | set(probe_lookup["gemma"])):
        values = []
        for key in rows:
            p = probe_lookup[key].get(pid)
            values.append(("PASS: " if p["passed"] else "FAIL: ") + json.dumps(p["call"].get("action", {}), ensure_ascii=False)
                          if p else "Not run")
        probe_details.append([pid, *values])
    md += [table(["Probe", "Qwen action", "Gemma action"], probe_details)]
    body += [htable(["Probe", "Qwen action", "Gemma action"], probe_details)]
    failure_rows = []
    for key in rows:
        for r in rows[key]:
            if r.get("failure") or r["policy_violations"] or not r.get("finished"):
                final = r["calls"][-1].get("action", {}) if r["calls"] else {}
                detail = r.get("failure", "")
                if detail == "invalid_action_schema" and final.get("action") == "finish" and "reason" not in final:
                    detail += ": final resource IDs supplied but required reason missing"
                if not r.get("finished") and not detail:
                    detail = "action budget exhausted without a valid finish"
                failure_rows.append([key, r["case_id"], detail, ", ".join(r["policy_violations"]) or "None"])
    md += ["## Failure and policy audit\n", table(["Model", "Case", "Failure detail", "Policy violation"], failure_rows)]
    body += ['<h2>Failure and policy audit</h2>', htable(["Model", "Case", "Failure detail", "Policy violation"], failure_rows)]
    if outcomes["observations"]:
        md += ["## Observed differences\n", "\n".join("- "+s for s in outcomes["observations"])+"\n"]
        body += ['<h2>Observed differences</h2><ul>'+''.join('<li>'+html.escape(s)+'</li>' for s in outcomes['observations'])+'</ul>']
    if outcomes.get("supervisor_statement"):
        md += ["## Suggested explanation to supervisors\n", outcomes["supervisor_statement"] + "\n"]
        body += ['<h2>Suggested explanation to supervisors</h2><p>'+html.escape(outcomes['supervisor_statement'])+'</p>']
    audit_rows = [[key, len(audit.get("models", {}).get(key, {}).get("duplicate_key_responses", [])),
                   audit.get("models", {}).get(key, {}).get("max_reported_prompt_plus_output_tokens", "unknown"),
                   audit.get("models", {}).get(key, {}).get("output_limit_events", "unknown")] for key in rows]
    md += ["## Raw-output audit\n", table(["Model", "Responses with duplicate JSON keys", "Maximum reported input + output tokens", "Output-token-limit events"], audit_rows)]
    body += ['<h2>Raw-output audit</h2>', htable(["Model", "Responses with duplicate JSON keys", "Maximum reported input + output tokens", "Output-token-limit events"], audit_rows)]
    capture_note = ("A logging-only issue was corrected: saved earlier requests retained later conversation turns. "
                    "The actual sent prefixes were reconstructed from recorded turns. Original captures and the original runner are preserved; "
                    "the audit verifies that model responses, tool observations, timings and scores are unchanged. See trace_correction.json.")
    md += [capture_note + "\n"]
    body += ['<p>'+html.escape(capture_note)+'</p>']
    csv_rows = []
    md += ["## All 40 paired cases\n", "Review scores: 2 = preserved/directly relevant; 1 = partial; 0 = wrong, absent or off-topic.\n"]
    body += ['<h2>All 40 paired cases</h2><p>Review: 2 = preserved/directly relevant; 1 = partial; 0 = wrong, absent or off-topic. Click a case to expand.</p>']
    for case in cases:
        cid = case["id"]
        md += [f"### {cid}\n", f"**Learner query:** {case['query']}\n", f"**Reference meaning:** {case['reference_english']}\n"]
        body += ['<details><summary>'+html.escape(cid)+'</summary><p dir="auto"><b>Learner query:</b> '+html.escape(case['query'])+
                 '</p><p><b>Reference meaning:</b> '+html.escape(case['reference_english'])+'</p><div class="pair">']
        csv_row = {"case_id": cid, "language": case["language"], "intent": case["intent"], "query": case["query"], "reference": case["reference_english"]}
        for key in rows:
            r = lookup[key].get(cid, {})
            review = reviews.get(cid, {}).get(key, {})
            selected = r.get("selected", [])
            proposed = proposed_resources(r)
            control = translation_lookup[key].get(cid, {})
            control_review = translation_reviews.get(cid, {}).get(key, {})
            action_names = " → ".join(c.get("action", {}).get("action", "invalid") for c in r.get("calls", []))
            pairs = [
                ("Translation in agent loop", translation(r) or "Not available"),
                ("Separate translation-only control", control.get("translation", "Not available")),
                ("Translation-control review /2", control_review.get("score", "Not reviewed")),
                ("Translation-control notes", control_review.get("notes", "Not reviewed")),
                ("Search query", r.get("first_query", "Not available")),
                ("Actions", action_names or "Not run"),
                ("Latency", fmt(r.get("total_wall_seconds"), " s")),
                ("Translation review /2", review.get("translation_score", "Not reviewed")),
                ("Top-1 relevance review /2", review.get("relevance_score", "Not reviewed")),
                ("Proposed top-1 relevance /2 (before schema rejection)", review.get("attempted_relevance_score", "Not reviewed")),
                ("Review notes", review.get("notes", "Not reviewed")),
                ("Policy violations", ", ".join(r.get("policy_violations", [])) or "None recorded"),
                ("Outcome", "Recommendation returned" if r.get("success") else r.get("failure", "No valid nonempty recommendation")),
            ]
            md += [f"**{key.title()}**\n", table(["Field", "Observed value"], pairs)]
            body += ['<article><h3>'+key.title()+'</h3>'+''.join('<p><b>'+html.escape(k)+':</b> '+html.escape(str(v))+'</p>' for k,v in pairs)]
            if proposed and not selected:
                md += ["**Proposed resource IDs rejected by the strict output schema (not returned recommendations):**\n"]
                body += ['<p><b>Proposed IDs rejected by the strict schema; not returned recommendations:</b></p>']
            for position, item in enumerate(proposed, 1):
                md += [f"{position}. [{item['title']}]({item['url']}) — retrieval score {item['relevance_score']:.3f}\n",
                       "> " + item["excerpt"].replace("\n", " ") + "\n"]
                body += ['<p><b>'+str(position)+'. <a href="'+html.escape(item['url'], quote=True)+'">'+html.escape(item['title'])+
                         '</a></b> · retrieval score '+str(item['relevance_score'])+'</p><blockquote>'+html.escape(item['excerpt'])+'</blockquote>']
                if position == 1:
                    for call in r.get("calls", []):
                        observation = call.get("observation", {})
                        if observation.get("resource_id") == item["resource_id"] and observation.get("excerpt"):
                            inspected = observation["excerpt"]
                            md += ["**Additional source evidence inspected by the model:**\n", "> " + inspected.replace("\n", " ") + "\n"]
                            body += ['<p><b>Additional evidence inspected by the model:</b></p><blockquote>'+html.escape(inspected)+'</blockquote>']
            body.append('</article>')
            csv_row.update({f"{key}_translation": translation(r), f"{key}_search_query": r.get("first_query", ""),
                f"{key}_translation_control": control.get("translation", ""), f"{key}_translation_control_score": control_review.get("score", ""),
                f"{key}_translation_control_notes": control_review.get("notes", ""),
                f"{key}_actions": action_names, f"{key}_latency_seconds": r.get("total_wall_seconds", ""),
                f"{key}_translation_review": review.get("translation_score", ""), f"{key}_relevance_review": review.get("relevance_score", ""),
                f"{key}_review_notes": review.get("notes", ""), f"{key}_urls": " | ".join(i["url"] for i in selected),
                f"{key}_proposed_urls": " | ".join(i["url"] for i in proposed), f"{key}_proposed_relevance": review.get("attempted_relevance_score", ""),
                f"{key}_success": r.get("success", False), f"{key}_policy_violations": ", ".join(r.get("policy_violations", []))})
        csv_rows.append(csv_row)
        body.append('</div></details>')
    md += ["## Limitations\n", "\n".join("- "+s for s in limits)+"\n", "## Source preservation and reproducibility\n",
        f"Checked {preservation['source_files_checked']} original source files. All unchanged: {preservation['all_original_sources_unchanged']}. "
        "See `source_integrity.json` and `source_snapshot_before.json`.\n",
        "See `README.md` for reproduction commands and scoring definitions. Raw evidence is in `results_qwen.jsonl`, "
        "`results_gemma.jsonl`, `policy_qwen.json`, `policy_gemma.json` and `environment.json`.\n"]
    body += ['<h2>Limitations</h2><ul>'+''.join('<li>'+html.escape(s)+'</li>' for s in limits)+'</ul>',
             '<h2>Source preservation</h2><p>'+html.escape(md[-2])+'</p><p>Raw evidence, methods and reproduction commands are in the adjacent evaluation files.</p>']
    (ROOT / "comparison_report.md").write_text("\n".join(md))
    css = 'body{font:16px/1.6 system-ui,sans-serif;color:#172a3a;background:#f8fafc;max-width:1200px;margin:auto;padding:36px}h1{font-size:38px;margin-bottom:0}h2{margin-top:36px}.subtitle{color:#567}section,details{background:white;border:1px solid #dce4ed;border-radius:8px;padding:18px;margin:14px 0}.table-wrap{overflow:auto}table{border-collapse:collapse;width:100%;background:white;font-size:14px}th,td{text-align:left;border:1px solid #dce4ed;padding:9px;vertical-align:top}th{background:#e8f0f8}.pair{display:grid;grid-template-columns:1fr 1fr;gap:24px}article{min-width:0}blockquote{margin:10px 0;padding:12px;background:#f1f5f9;font-size:13px;white-space:pre-wrap}a{color:#145b9e;overflow-wrap:anywhere}summary{cursor:pointer;font-weight:600}@media(max-width:800px){.pair{grid-template-columns:1fr}}@media print{body{padding:0;background:white;font-size:10pt}details{break-inside:avoid}details>*,details:not([open])>*{display:block}summary{display:block}.pair{display:block}article{break-inside:avoid}a{color:black}}'
    print_button = '<button class="print-button" onclick="document.querySelectorAll(\'details\').forEach(d=>d.open=true);window.print()">Print / save as PDF</button>'
    (ROOT / "comparison_report.html").write_text('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Qwen versus Gemma — measured comparison</title><style>'+css+'@media print{.print-button{display:none}}</style><body>'+print_button+''.join(body)+'</body></html>')
    with (ROOT / "comparison.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(csv_rows[0]))
        writer.writeheader()
        writer.writerows(csv_rows)
    (ROOT / "summary.json").write_text(json.dumps(summaries, indent=2) + "\n")
    print(json.dumps(summaries, indent=2))
    print("Original sources unchanged:", preservation["all_original_sources_unchanged"])


if __name__ == "__main__":
    main()
