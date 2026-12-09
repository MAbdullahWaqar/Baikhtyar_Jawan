"use client";

import { useState } from "react";
import { RefreshCw } from "lucide-react";
import type { QuizItem, SkillLevel } from "@/components/lessons/types";

type Props = { items: QuizItem[]; loading: boolean; level: SkillLevel };

/** Self-check questions with answers hidden until asked for. */
export default function QuizPanel({ items, loading, level }: Props) {
  const [revealed, setRevealed] = useState<Record<number, boolean>>({});
  return (
    <section className="rounded-2xl border-2 border-brand-900 bg-white p-5">
      <h3 className="display text-2xl">Test yourself</h3>
      <p className="mt-1 text-sm text-brand-500">Questions at {level} level. Try each one in your own words, then check the answer.</p>
      {loading ? (
        <p className="mt-4 flex items-center gap-2 text-sm text-brand-500">
          <RefreshCw className="h-4 w-4 animate-spin" /> Preparing questions…
        </p>
      ) : items.length === 0 ? (
        <p className="mt-4 text-sm text-brand-500">No questions are available for this topic yet.</p>
      ) : (
        <ol className="mt-4 space-y-3">
          {items.map((q, index) => (
            <li key={index} className="rounded-xl bg-brand-50 p-4">
              <p className="flex flex-wrap items-center gap-2 text-[10px] font-extrabold uppercase tracking-[0.1em]">
                <span className="rounded bg-brand-900 px-2 py-0.5 text-spark-400">Q{index + 1}</span>
                <span className="rounded bg-brand-200 px-2 py-0.5 text-brand-700">{q.difficulty}</span>
                <span className="rounded bg-spark-300 px-2 py-0.5 text-brand-900">{q.knowledge_dimension}</span>
              </p>
              <p className="mt-2 text-sm font-bold">{q.question}</p>
              <button type="button" onClick={() => setRevealed((prev) => ({ ...prev, [index]: !prev[index] }))} className="mt-2 text-xs font-extrabold text-spark-600 underline underline-offset-4">
                {revealed[index] ? "Hide answer" : "Show answer"}
              </button>
              {revealed[index] ? <p className="mt-2 rounded-lg border border-brand-200 bg-white p-3 text-sm">{q.answer}</p> : null}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
