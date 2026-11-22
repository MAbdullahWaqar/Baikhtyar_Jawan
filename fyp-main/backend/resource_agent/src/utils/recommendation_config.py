"""Component-only settings. Paths resolve relative to resource_agent, never cwd."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class RecommendationConfig:
    model: str = "qwen3:4b-instruct-2507-q4_K_M"
    ollama_host: str = "http://127.0.0.1:11434"
    data_paths: list[str] = field(default_factory=lambda: ["../data/resources"])
    local_threshold: float = 0.35
    web_threshold: float = 0.45
    candidate_count: int = 6
    result_count: int = 3
    max_steps: int = 6
    max_local_searches: int = 2
    max_web_searches: int = 1
    max_inspections: int = 2
    context_length: int = 8192
    max_tokens: int = 384
    llm_timeout: int = 180
    verify_web_links: bool = True
    link_timeout: int = 6
    preferred_domains: list[str] = field(default_factory=list)

    def __post_init__(self):
        for name in ("local_threshold", "web_threshold"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        for name in ("candidate_count", "result_count", "max_steps", "max_local_searches",
                     "max_web_searches", "max_inspections", "context_length", "max_tokens",
                     "llm_timeout", "link_timeout"):
            if type(getattr(self, name)) is not int or getattr(self, name) < 1:
                raise ValueError(f"{name} must be a positive integer")
        if self.candidate_count > 10 or self.result_count > self.candidate_count or self.max_steps < 3:
            raise ValueError("Require result_count <= candidate_count <= 10 and max_steps >= 3")
        if not self.data_paths or any(not isinstance(p, str) or not p.strip() for p in self.data_paths):
            raise ValueError("data_paths must contain nonempty paths")
        if type(self.verify_web_links) is not bool:
            raise ValueError("verify_web_links must be boolean")

    def resolved_paths(self) -> list[Path]:
        return [(ROOT / p).resolve() for p in self.data_paths]


def load_recommendation_config(path: str | Path | None = None) -> RecommendationConfig:
    raw = json.loads(Path(path or ROOT / "config/recommendation.json").read_text(encoding="utf-8"))
    # Deliberately ignore shared LLAMA_CPP_* and model settings used by teammates.
    for env, key in (("RESOURCE_AGENT_MODEL", "model"), ("RESOURCE_AGENT_OLLAMA_HOST", "ollama_host")):
        if os.environ.get(env):
            raw[key] = os.environ[env]
    if os.environ.get("RESOURCE_AGENT_DATA_PATHS"):
        raw["data_paths"] = os.environ["RESOURCE_AGENT_DATA_PATHS"].split(os.pathsep)
    return RecommendationConfig(**raw)
