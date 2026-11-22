"""Opt-in actual Qwen/corpus checks. Tavily is replaced by a counting empty tool.

Run explicitly with a local Ollama server. Never downloads a model or calls web
search. Saves measured traces next to this script for review.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.agent.recommendation_agent import RecommendationAgent
from src.tools.local_resources import LocalResourceIndex
from src.tools.tavily_tool import TavilySearchResponse
from src.utils.recommendation_config import load_recommendation_config


class EmptyWeb:
    def __init__(self):
        self.calls = 0

    def search(self, query, **kwargs):
        self.calls += 1
        return TavilySearchResponse(query, error="controlled_web_unavailable")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="http://127.0.0.1:11435")
    args = parser.parse_args()
    cfg = load_recommendation_config()
    cfg.ollama_host = args.host
    web = EmptyWeb()
    agent = RecommendationAgent(cfg, tavily=web)
    cases = [
        ("english", "How do I measure voltage drop in a car starter cable under load?"),
        ("urdu", "گاڑی کی بیٹری رات بھر کھڑی رہنے سے بیٹھ جاتی ہے۔ کرنٹ لیک کیسے چیک کروں؟"),
        ("roman_urdu", "gari ki battery raat ko baith jati hai, parasitic current draw kaise check karun?"),
        ("mixed", "Car relay کی coil اور contacts کیسے test کرتے ہیں؟"),
    ]
    report = {"started_utc": datetime.now(timezone.utc).isoformat(), "model": cfg.model,
              "settings": cfg.__dict__, "cases": [], "live_tavily_called": False}
    for language, query in cases:
        before = web.calls
        result = agent.run(query)
        passed = result.package.status == "success" and web.calls == before and all(
            item.origin == "local" for item in result.package.resources)
        report["cases"].append({"language": language, "passed": passed, **result.to_log_record()})
        print(json.dumps({"language": language, "status": result.package.status,
                          "resources": len(result.package.resources), "web_calls": web.calls - before,
                          "seconds": round(result.total_latency_s, 2), "passed": passed}), flush=True)
        (Path(__file__).parent / "live_smoke_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    # Same actual model with an empty in-memory index; exercise tool fallback.
    empty_agent = RecommendationAgent(cfg, tavily=web, index=LocalResourceIndex([]))
    before = web.calls
    result = empty_agent.run("Find a tutorial on automotive CAN bus oscilloscope testing")
    passed = result.package.status == "no_results" and web.calls - before == 1
    report["cases"].append({"language": "empty_corpus_web_error", "passed": passed, **result.to_log_record()})
    report["all_passed"] = all(c["passed"] for c in report["cases"])
    report["local_resource_count"] = len(agent.index.resources)
    (Path(__file__).parent / "live_smoke_results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"fallback_passed": passed, "all_passed": report["all_passed"]}), flush=True)
    return 0 if report["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
