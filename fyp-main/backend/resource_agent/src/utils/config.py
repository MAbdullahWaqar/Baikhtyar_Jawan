"""Centralized configuration loading.

Reads config/config.yaml, then applies environment overrides:
  - DEBUG           -> config.debug
  - TAVILY_API_KEY  -> config.tavily_api_key (never written to disk/logs)
  - LLAMA_CPP_BASE_URL / LLAMA_CPP_MODEL -> shared inference server / alias
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

try:  # optional, but recommended for local dev
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - dotenv is a declared dependency
    def load_dotenv(*_args, **_kwargs):  # type: ignore
        return False


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
DEFAULT_PROMPT_PATH = PROJECT_ROOT / "prompts" / "resource_agent_system.txt"


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class LLMConfig:
    provider: str = "llama.cpp"
    model: str = "learner-backbone"
    host: str = "http://127.0.0.1:8080/v1"
    temperature: float = 0.0
    context_length: int = 8192
    max_tokens: int = 1024
    format_json: bool = True
    request_timeout: int = 180


@dataclass
class AgentConfig:
    max_search_calls: int = 2
    max_fetch_calls: int = 3
    max_agent_steps: int = 6


@dataclass
class TavilyConfig:
    max_results: int = 5
    search_depth: str = "basic"
    timeout: int = 30
    include_domains: list[str] = field(default_factory=list)
    exclude_domains: list[str] = field(default_factory=list)


@dataclass
class FetcherConfig:
    max_page_chars: int = 6000
    request_timeout: int = 15
    max_bytes: int = 2_000_000
    max_url_length: int = 2048
    user_agent: str = "ResourceAgent/1.0 (+local educational resource agent)"
    # Verify that finally-selected links actually resolve; drop dead ones.
    verify_links: bool = True
    verify_timeout: int = 6
    # YouTube videos below this view count are discarded (0 disables the gate).
    min_youtube_views: int = 5_000


@dataclass
class LoggingConfig:
    dir: str = "logs"
    level: str = "INFO"


@dataclass
class Config:
    llm: LLMConfig = field(default_factory=LLMConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    tavily: TavilyConfig = field(default_factory=TavilyConfig)
    fetcher: FetcherConfig = field(default_factory=FetcherConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    debug: bool = False
    tavily_api_key: str | None = None
    project_root: Path = PROJECT_ROOT
    system_prompt_path: Path = DEFAULT_PROMPT_PATH

    def load_system_prompt(self) -> str:
        return Path(self.system_prompt_path).read_text(encoding="utf-8").strip()


def _section(raw: dict, name: str) -> dict:
    value = raw.get(name)
    return value if isinstance(value, dict) else {}


def load_config(path: str | Path | None = None) -> Config:
    """Load configuration from YAML + environment. Environment always wins."""
    load_dotenv(PROJECT_ROOT / ".env")

    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    raw: dict = {}
    if cfg_path.exists():
        with open(cfg_path, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}

    llm = LLMConfig(**{**LLMConfig().__dict__, **_section(raw, "llm")})
    agent = AgentConfig(**{**AgentConfig().__dict__, **_section(raw, "agent")})
    tavily = TavilyConfig(**{**TavilyConfig().__dict__, **_section(raw, "tavily")})
    fetcher = FetcherConfig(**{**FetcherConfig().__dict__, **_section(raw, "fetcher")})
    logging_cfg = LoggingConfig(**{**LoggingConfig().__dict__, **_section(raw, "logging")})

    debug = _as_bool(os.environ.get("DEBUG"), _as_bool(raw.get("debug"), False))

    # Environment convenience overrides.
    if llm.provider != "llama.cpp":
        raise ValueError("The resource agent requires llama.cpp")
    if os.environ.get("LLAMA_CPP_BASE_URL"):
        llm.host = os.environ["LLAMA_CPP_BASE_URL"]
    if os.environ.get("LLAMA_CPP_MODEL"):
        llm.model = os.environ["LLAMA_CPP_MODEL"]
    if os.environ.get("LLAMA_CPP_CONTEXT_TOKENS"):
        llm.context_length = int(os.environ["LLAMA_CPP_CONTEXT_TOKENS"])

    return Config(
        llm=llm,
        agent=agent,
        tavily=tavily,
        fetcher=fetcher,
        logging=logging_cfg,
        debug=debug,
        tavily_api_key=os.environ.get("TAVILY_API_KEY") or None,
        project_root=PROJECT_ROOT,
        system_prompt_path=DEFAULT_PROMPT_PATH,
    )
