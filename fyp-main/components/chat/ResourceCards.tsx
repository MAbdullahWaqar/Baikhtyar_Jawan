import { ArrowUpRight, FileText, Newspaper, PlayCircle } from "lucide-react";
import type { ChatResource } from "@/components/chat/types";

function icon(type: string) {
  const kind = type.toLowerCase();
  return kind.includes("video") ? PlayCircle : kind.includes("pdf") ? FileText : Newspaper;
}

function host(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export default function ResourceCards({ resources, label }: { resources: ChatResource[]; label: string }) {
  return (
    <ul aria-label={label} className="mt-4 grid gap-2.5 sm:grid-cols-2">
      {resources.map((resource) => {
        const Icon = icon(resource.type);
        return (
          <li key={resource.url}>
            <a
              href={resource.url}
              target="_blank"
              rel="noopener noreferrer"
              className="group flex h-full items-start gap-3 rounded-xl border-2 border-brand-200 bg-brand-50 p-3 transition hover:border-brand-900 hover:bg-spark-300/30"
            >
              <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-900 text-spark-400">
                <Icon className="h-4 w-4" />
              </span>
              <span className="min-w-0 flex-1">
                <span className="line-clamp-2 text-sm font-bold leading-snug">{resource.title}</span>
                <span className="mt-1 block truncate text-xs text-brand-500" dir="ltr">{host(resource.url)}</span>
              </span>
              <ArrowUpRight className="h-4 w-4 shrink-0 text-brand-400 transition group-hover:text-brand-900" />
            </a>
          </li>
        );
      })}
    </ul>
  );
}
