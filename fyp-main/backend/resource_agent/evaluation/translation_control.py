"""All-case, schema-constrained translation control; separate from agent-loop scores."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time

from benchmark import MODELS, OPTIONS, append
from probe_models import request

ROOT = Path(__file__).resolve().parent
SYSTEM = """Translate the learner's automotive electrical question into faithful English.
The input may be English, Urdu script, Roman Urdu, or mixed language. Interpret automotive
terms using context. Preserve all symptoms, components, conditions, negation and numerical
values. For English input preserve the original meaning. Do not answer the question, add a
diagnosis, or propose resources. Return exactly one JSON object with the field translation."""
SCHEMA = {"type": "object", "properties": {"translation": {"type": "string"}},
          "required": ["translation"], "additionalProperties": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=MODELS)
    args = parser.parse_args()
    options = {**OPTIONS, "num_predict": 192}
    manifest = {"system": SYSTEM, "schema": SCHEMA, "options": options,
                "reason": "Separate semantic translation from agent-action formatting failures; all 40 original cases, no cherry-picking.",
                "predeclared_utc": "2026-10-21", "not_a_replacement_for_original_agent_run": True}
    path = ROOT / "translation_control_manifest.json"
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise SystemExit("Control manifest changed")
    else:
        path.write_text(json.dumps(manifest, indent=2) + "\n")
    output = ROOT / f"translation_{args.model}.jsonl"
    completed = {json.loads(s)["case_id"] for s in output.read_text().splitlines()} if output.exists() else set()
    for i, case in enumerate(json.loads((ROOT / "cases.json").read_text()), 1):
        if case["id"] in completed:
            continue
        payload = {"model": MODELS[args.model], "stream": False, "think": False,
                   "keep_alive": "10m", "format": SCHEMA, "options": options,
                   "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": case["query"]}]}
        record = {"case_id": case["id"], "language": case["language"], "request": payload,
                  "started_utc": datetime.now(timezone.utc).isoformat()}
        started = time.perf_counter()
        try:
            response = request("/api/chat", payload)
            record["response"] = response
            data = json.loads(response["message"]["content"])
            if response.get("done_reason") == "length" or not isinstance(data.get("translation"), str) or not data["translation"].strip():
                raise ValueError("Missing, empty or truncated translation")
            record["translation"] = data["translation"]
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
        record["wall_seconds"] = time.perf_counter() - started
        append(output, record)
        print(args.model, "translation", f"{i}/40", case["id"], "OK" if "translation" in record else record["error"], flush=True)
    request("/api/generate", {"model": MODELS[args.model], "keep_alive": 0})


if __name__ == "__main__":
    main()
