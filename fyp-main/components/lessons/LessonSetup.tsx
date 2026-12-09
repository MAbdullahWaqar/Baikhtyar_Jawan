import { RefreshCw, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { fieldControl, FieldLabel } from "@/components/forms/fields";
import { MODES, isTopicMode } from "@/components/lessons/constants";
import type { TutorMode } from "@/components/lessons/types";

type Props = {
  mode: TutorMode;
  onModeChange: (mode: TutorMode) => void;
  topic: string;
  onTopicChange: (value: string) => void;
  query: string;
  onQueryChange: (value: string) => void;
  isLoading: boolean;
  onGenerate: () => void;
};

export default function LessonSetup({ mode, onModeChange, topic, onTopicChange, query, onQueryChange, isLoading, onGenerate }: Props) {
  return (
    <section className="space-y-5 rounded-2xl border-2 border-brand-900 bg-white p-5">
      <h2 className="display text-2xl">What would you like to do?</h2>

      <div className="grid grid-cols-2 gap-2">
        {MODES.map(({ id, title, desc, Icon }) => {
          const on = mode === id;
          return (
            <button
              key={id}
              type="button"
              aria-pressed={on}
              onClick={() => onModeChange(id)}
              className={`rounded-xl border-2 p-3 text-start transition ${
                on ? "border-brand-900 bg-spark-400 text-brand-900" : "border-brand-200 bg-white hover:border-brand-500"
              }`}
            >
              <Icon className="h-5 w-5" />
              <span className="mt-2 block text-sm font-extrabold">{title}</span>
              <span className={`mt-0.5 block text-[11px] leading-snug ${on ? "text-brand-800" : "text-brand-400"}`}>{desc}</span>
            </button>
          );
        })}
      </div>

      {isTopicMode(mode) ? (
        <div>
          <FieldLabel htmlFor="topic">Topic or learning goal</FieldLabel>
          <input id="topic" type="text" value={topic} onChange={(e) => onTopicChange(e.target.value)} className={fieldControl} placeholder="e.g. Battery voltage and alternator charging" />
        </div>
      ) : (
        <div>
          <FieldLabel htmlFor="query">Describe the problem or question</FieldLabel>
          <textarea id="query" rows={4} value={query} onChange={(e) => onQueryChange(e.target.value)} className={fieldControl} placeholder="Describe the symptom, or ask in English, Urdu or Roman Urdu…" />
        </div>
      )}

      <Button type="button" variant="dark" disabled={isLoading} onClick={onGenerate} className="w-full !py-4">
        {isLoading ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
        {isLoading ? "Preparing your lesson…" : "Create my lesson"}
      </Button>
    </section>
  );
}
