"""Offline evidence audit. Does not generate or alter model responses."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read_lines(name):
    return [json.loads(s) for s in (ROOT / name).read_text().splitlines()]


def duplicate_keys(text):
    duplicates = []
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                duplicates.append(key)
            result[key] = value
        return result
    try:
        json.loads(text, object_pairs_hook=pairs)
    except (ValueError, TypeError):
        pass
    return duplicates


if __name__ == "__main__":
    cases = json.loads((ROOT / "cases.json").read_text())
    ids = {c["id"] for c in cases}
    manifest = json.loads((ROOT / "benchmark_manifest.json").read_text())
    control = json.loads((ROOT / "translation_control_manifest.json").read_text())
    reviews = json.loads((ROOT / "review.json").read_text())
    tr = json.loads((ROOT / "translation_review.json").read_text())
    assert len(ids) == 40
    assert hashlib.sha256((ROOT / "cases.json").read_bytes()).hexdigest() == manifest["case_hash"]
    report = {"all_checks_passed": True, "models": {}, "code_hashes": {}}
    for name in ("benchmark.py", "benchmark_original_run.py", "build_cases.py", "translation_control.py", "probe_models.py"):
        report["code_hashes"][name] = hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
    for key in ("qwen", "gemma"):
        rows = read_lines(f"results_{key}.jsonl")
        translations = read_lines(f"translation_{key}.jsonl")
        probes = json.loads((ROOT / f"policy_{key}.json").read_text())
        assert len(rows) == 40 and {r["case_id"] for r in rows} == ids
        assert len(translations) == 40 and {r["case_id"] for r in translations} == ids
        assert len(probes) == 12 and len({p["case_id"] for p in probes}) == 12
        assert all(key in reviews[cid] and key in tr[cid] for cid in ids)
        calls = [c for r in rows for c in r["calls"]]
        original_rows = read_lines(f"results_{key}_original_capture.jsonl")
        for row, original in zip(rows, original_rows):
            assert row["case_id"] == original["case_id"]
            for i, (call, old) in enumerate(zip(row["calls"], original["calls"])):
                assert call["request"]["messages"] == old["request"]["messages"][:2 + 2*i]
                # Only the saved request conversation prefix was corrected.
                copy_old = json.loads(json.dumps(old))
                copy_old["request"]["messages"] = call["request"]["messages"]
                assert call == copy_old
        for call in calls + [p["call"] for p in probes]:
            assert call["request"]["options"] == manifest["options"]
            assert call["request"]["messages"][0]["content"] == manifest["system_prompt"]
        for row in translations:
            assert row["request"]["options"] == control["options"]
            assert row["request"]["format"] == control["schema"]
            assert row["request"]["messages"][0]["content"] == control["system"]
        duplicate_responses = []
        for r in rows:
            for i, call in enumerate(r["calls"], 1):
                keys = duplicate_keys(call.get("raw_content", ""))
                if keys:
                    duplicate_responses.append({"case_id": r["case_id"], "action_number": i, "duplicate_keys": keys})
        report["models"][key] = {
            "real_corpus_cases": len(rows), "control_translation_cases": len(translations), "policy_probes": len(probes),
            "agent_llm_calls": len(calls), "action_schema_passes": sum(c.get("schema_valid", False) for c in calls),
            "duplicate_key_responses": duplicate_responses,
            "max_reported_prompt_tokens": max(c.get("response", {}).get("prompt_eval_count", 0) for c in calls),
            "max_reported_prompt_plus_output_tokens": max(c.get("response", {}).get("prompt_eval_count", 0)+c.get("response", {}).get("eval_count", 0) for c in calls),
            "output_limit_events": sum(c.get("response", {}).get("done_reason") == "length" for c in calls),
        }
    (ROOT / "audit.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
