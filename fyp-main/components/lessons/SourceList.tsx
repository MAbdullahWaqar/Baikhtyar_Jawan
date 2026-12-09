import type { RetrievedSource } from "@/components/lessons/types";

/** Curriculum passages the answer was built from, collapsed by default. */
export default function SourceList({ sources }: { sources: RetrievedSource[] }) {
  if (sources.length === 0) return null;
  return (
    <details className="rounded-xl border-2 border-brand-200 bg-white">
      <summary className="cursor-pointer select-none px-4 py-3 text-xs font-extrabold uppercase tracking-[0.1em] text-brand-600">
        Curriculum sources used ({sources.length})
      </summary>
      <ul className="space-y-3 px-4 pb-4">
        {sources.map((source, index) => (
          <li key={index} className="rounded-lg bg-brand-50 p-3 text-sm">
            <p className="flex flex-wrap items-center gap-2 font-bold">
              <span className="rounded bg-brand-900 px-1.5 py-0.5 text-[10px] font-extrabold uppercase text-spark-400">{source.curriculum_body || "Reference"}</span>
              {source.citation || source.source}
            </p>
            <p className="mt-1 text-xs font-medium text-brand-600">{source.topic}</p>
            {source.snippet ? <p className="mt-2 text-xs italic leading-relaxed text-brand-500">&ldquo;{source.snippet}…&rdquo;</p> : null}
          </li>
        ))}
      </ul>
    </details>
  );
}
