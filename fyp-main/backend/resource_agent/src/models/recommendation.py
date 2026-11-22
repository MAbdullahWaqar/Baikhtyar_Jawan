"""Additive contracts: the original ResourcePackage fields remain available."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal
from pydantic import Field

from .schemas import ResourceItem, ResourcePackage
from ..agent.state import AgentState


class RecommendationItem(ResourceItem):
    resource_id: str
    description: str = ""
    origin: Literal["local", "web"]
    title_kind: str = "provided"
    topics: list[str] = Field(default_factory=list)
    document_refs: list[str] = Field(default_factory=list)
    source_files: list[str] = Field(default_factory=list)
    accessibility: str = "not_checked"


class RecommendationPackage(ResourcePackage):
    resources: list[RecommendationItem] = Field(default_factory=list)
    status: Literal["success", "no_results", "error"] = "no_results"
    translated_query: str = ""
    web_fallback_used: bool = False
    message: str = ""
    diagnostics: list[str] = Field(default_factory=list)


@dataclass
class RecommendationResult:
    package: RecommendationPackage
    state: AgentState
    status: str
    error: str | None = None
    total_latency_s: float = 0.0
    trajectory: list[dict[str, Any]] = field(default_factory=list)

    def to_log_record(self):
        return {"status": self.status, "error": self.error,
                "total_latency_s": self.total_latency_s, "metrics": self.state.metrics(),
                "trajectory": self.trajectory, "final_package": self.package.model_dump()}
