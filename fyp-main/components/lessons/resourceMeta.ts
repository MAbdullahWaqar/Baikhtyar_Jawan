import type { RecommendedResource } from "@/components/lessons/types";

/** Where a recommended resource came from; shown only in the technical details. */
const ORIGIN_LABELS: Record<string, string> = {
  catalogue: "Catalogue",
  curriculum_index: "Curriculum transcripts",
  web_cache: "Cache",
  tavily: "Tavily",
  wikipedia: "Wikipedia",
  youtube: "YouTube API",
  ddgs: "Search engine (DDGS)",
  searxng: "Search engine (SearXNG)",
};

export const ROUTING_LABELS: Record<string, string> = {
  local_only: "Answered from the catalogue",
  web_supplement: "Catalogue + web",
  web_only: "Web only",
};

export const formatMs = (ms?: number) =>
  ms == null ? "—" : ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`;

export function originLabel(resource: RecommendedResource): string {
  const key = resource.origin || "";
  if (key === "web_cache") return `Cache (from ${ORIGIN_LABELS[resource.provider || ""] || resource.provider || "web"})`;
  return ORIGIN_LABELS[key] || key || resource.source || "Unknown";
}

/** Plain label for the kind of resource. */
export function resourceKind(type: string): "video" | "pdf" | "article" {
  const t = type.toLowerCase();
  return t.includes("video") ? "video" : t.includes("pdf") ? "pdf" : "article";
}
