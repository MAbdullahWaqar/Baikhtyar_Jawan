import { ArrowUpRight, FileText, Newspaper, PlayCircle } from "lucide-react";
import { resourceKind } from "@/components/lessons/resourceMeta";
import type { RecommendedResource } from "@/components/lessons/types";

const KINDS = {
  video: { Icon: PlayCircle, label: "Video" },
  pdf: { Icon: FileText, label: "PDF" },
  article: { Icon: Newspaper, label: "Article" },
};

/** Videos, articles and PDFs shown straight under the answer. */
export default function ResourceList({ resources }: { resources: RecommendedResource[] }) {
  if (resources.length === 0) return null;
  return (
    <section aria-labelledby="go-deeper">
      <h3 id="go-deeper" className="display text-2xl">
        Go deeper
      </h3>
      <p className="mt-1 text-sm text-brand-500">Picked for this lesson and checked to be working.</p>
      <ul className="mt-4 grid gap-3 sm:grid-cols-3">
        {resources.map((resource, index) => {
          const { Icon, label } = KINDS[resourceKind(resource.type)];
          return (
            <li key={`${resource.url}-${index}`}>
              <a
                href={resource.url}
                target="_blank"
                rel="noreferrer"
                className="group flex h-full flex-col justify-between rounded-xl border-2 border-brand-900 bg-white p-4 transition hover:-translate-y-0.5 hover:bg-spark-400"
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-[0.12em] text-spark-600 group-hover:text-brand-900">
                    <Icon className="h-4 w-4" />
                    {label}
                  </span>
                  <ArrowUpRight className="h-4 w-4 transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5" />
                </div>
                <p className="mt-3 text-sm font-bold leading-snug">{resource.title}</p>
                <p className="mt-2 break-all text-xs text-brand-400 group-hover:text-brand-800">{resource.source}</p>
              </a>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
