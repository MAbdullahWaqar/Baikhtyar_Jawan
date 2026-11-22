"""Standalone entry point; imports no teaching, RAG, memory or frontend modules."""
from __future__ import annotations

import argparse
import json
from src.agent.recommendation_agent import RecommendationAgent
from src.utils.recommendation_config import load_recommendation_config


def main():
    parser = argparse.ArgumentParser(description="Local-first Qwen resource recommendation")
    parser.add_argument("query")
    parser.add_argument("--level", choices=("beginner", "intermediate", "advanced"), default="beginner")
    parser.add_argument("--config", help="Component JSON configuration file")
    parser.add_argument("--trace", action="store_true", help="Include tool actions and diagnostics")
    args = parser.parse_args()
    result = RecommendationAgent(load_recommendation_config(args.config)).run(args.query, args.level)
    print(json.dumps(result.to_log_record() if args.trace else result.package.model_dump(),
                     ensure_ascii=False, indent=2))
    return 1 if result.package.status == "error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
