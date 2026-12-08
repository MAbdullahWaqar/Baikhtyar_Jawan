"""Extract actual model proposals for review, independently of schema acceptance."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def proposed_resources(record):
    """Recover only previously retrieved, threshold-qualified IDs; never repair output."""
    if record.get("selected"):
        return record["selected"]
    seen = {}
    for call in record.get("calls", []):
        for item in call.get("observation", {}).get("results", []):
            if not isinstance(item, dict) or not item.get("qualifies"):
                continue
            rid = item["resource_id"]
            if rid not in seen or item["relevance_score"] > seen[rid]["relevance_score"]:
                seen[rid] = item
    final = record.get("calls", [{}])[-1].get("action", {})
    ids = final.get("resource_ids", [])
    if final.get("action") != "finish" or not isinstance(ids, list):
        return []
    return [seen[rid] for rid in ids if isinstance(rid, str) and rid in seen]


def inspection(record, rid):
    return [c["observation"]["excerpt"] for c in record.get("calls", [])
            if c.get("observation", {}).get("resource_id") == rid and c["observation"].get("excerpt")]


def translation(record):
    return record.get("translation") or record.get("calls", [{}])[0].get("action", {}).get("translation", "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=40)
    parser.add_argument("--unreviewed", action="store_true")
    args = parser.parse_args()
    reviews = json.loads((ROOT / "review.json").read_text())
    rows = [json.loads(s) for s in (ROOT / f"results_{args.model}.jsonl").read_text().splitlines()]
    for r in rows[args.start:args.end]:
        if args.unreviewed and args.model in reviews.get(r["case_id"], {}):
            continue
        print("\nID", r["case_id"], "\nTRANSLATION", translation(r), "\nQUERY", r.get("first_query"))
        print("STATUS", "accepted" if r.get("selected") else "not accepted", r.get("failure"), r.get("policy_violations"))
        proposed = proposed_resources(r)
        if proposed:
            p = proposed[0]
            print("PROPOSED TOP1", p["url"], p["title"], "\nEXCERPT", p["excerpt"])
            for text in inspection(r, p["resource_id"]):
                print("INSPECTION", text)
