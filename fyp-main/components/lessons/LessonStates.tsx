import { BookOpen, RefreshCw } from "lucide-react";

const STEPS = ["Searching the curriculum", "Matching it to your level and language", "Finding videos and articles"];

export function LoadingCard({ level, language }: { level: string; language: string }) {
  return (
    <div className="flex min-h-[26rem] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-brand-300 bg-white/70 p-8 text-center" aria-live="polite">
      <RefreshCw className="h-9 w-9 animate-spin text-spark-600" />
      <p className="display mt-5 text-2xl">Preparing your lesson</p>
      <p className="mt-2 text-sm text-brand-500">
        Written for {level} level in {language}. This can take a minute.
      </p>
      <ul className="mt-6 space-y-2 text-sm font-medium text-brand-600">
        {STEPS.map((step, i) => (
          <li key={step} className="flex items-center gap-2" style={{ opacity: 1 - i * 0.15 }}>
            <span className="h-2 w-2 animate-pulse rounded-full bg-spark-500" style={{ animationDelay: `${i * 300}ms` }} />
            {step}
          </li>
        ))}
      </ul>
    </div>
  );
}

export function EmptyCard() {
  return (
    <div className="flex min-h-[26rem] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-brand-300 bg-white/70 p-8 text-center">
      <BookOpen className="h-12 w-12 text-brand-300" strokeWidth={1.4} />
      <p className="display mt-5 text-3xl">Ready when you are</p>
      <p className="mt-3 max-w-md text-sm leading-relaxed text-brand-500">
        Choose your level and language, pick what you want to do, then create your lesson. Videos, articles and PDFs for the topic appear right under the answer.
      </p>
    </div>
  );
}
