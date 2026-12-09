import { RefreshCw } from "lucide-react";
import { ROUTING_LABELS, formatMs, originLabel } from "@/components/lessons/resourceMeta";
import type { AgentStatus, RecommendedResource, Telemetry } from "@/components/lessons/types";

type Props = {
  status: AgentStatus | null;
  loadingStatus: boolean;
  onRefresh: () => void;
  telemetry: Telemetry | null;
  maxRerankScore: number | null;
  resources: RecommendedResource[];
};

const chip = "rounded border border-brand-200 bg-white px-1.5 py-0.5 font-mono text-[10px] text-brand-600";

/** Everything an engineer or evaluator may want to inspect, kept out of the learner's way. */
export default function TechnicalDetails({ status, loadingStatus, onRefresh, telemetry, maxRerankScore, resources }: Props) {
  const summary = resources[0];
  const stages = summary?.stage_ms || {};
  return (
    <details className="rounded-xl border-2 border-brand-200 bg-white text-sm">
      <summary className="cursor-pointer select-none px-4 py-3 text-xs font-extrabold uppercase tracking-[0.1em] text-brand-500">
        Technical details
      </summary>
      <div className="space-y-4 px-4 pb-4 text-xs text-brand-600">
        <p className="flex flex-wrap items-center gap-2">
          <span className="font-bold text-brand-800">Engine:</span>
          {loadingStatus ? "checking…" : status ? `${status.model} · ${status.rag_document_count} passages (${status.rag_parent_count || 0} sections)` : "offline"}
          <button type="button" onClick={onRefresh} className="rounded p-1 hover:bg-brand-100" aria-label="Refresh engine status">
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </p>
        {maxRerankScore !== null && <p><span className="font-bold text-brand-800">Top relevance:</span> {(maxRerankScore * 100).toFixed(1)}%</p>}
        {telemetry?.tokens_per_sec ? (
          <p className="font-mono">
            {String(telemetry.generated_tokens)} tok · {telemetry.tokens_per_sec} tok/s · {((telemetry.total_ms ?? 0) / 1000).toFixed(1)}s
          </p>
        ) : null}

        {resources.length > 0 && (
          <div className="space-y-2">
            <p>
              <span className="font-bold text-brand-800">Resource search:</span>{" "}
              {summary?.routing ? ROUTING_LABELS[summary.routing] || summary.routing : "catalogue → cache → web → filter → rank → select → verify"} · total {formatMs(summary?.search_total_ms)}
            </p>
            {Object.keys(stages).length > 0 && (
              <p className="flex flex-wrap gap-1.5">
                {Object.entries(stages).map(([stage, ms]) => (
                  <span key={stage} className={chip}>{stage.replace(/_/g, " ")}: {formatMs(ms)}</span>
                ))}
              </p>
            )}
            <ul className="space-y-1">
              {resources.map((r, i) => (
                <li key={`${r.url}-${i}`} className="rounded bg-brand-50 px-2 py-1.5">
                  <span className="font-bold text-brand-800">{r.type}</span> · {originLabel(r)} · found in {formatMs(r.retrieval_ms)} · link check{" "}
                  {r.verify_ms == null ? "—" : r.verify_ms === 0 ? "remembered" : formatMs(r.verify_ms)}
                  {r.link_status ? ` (${r.link_status})` : ""}
                  {r.score != null ? ` · score ${r.score.toFixed(2)}` : ""}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </details>
  );
}
