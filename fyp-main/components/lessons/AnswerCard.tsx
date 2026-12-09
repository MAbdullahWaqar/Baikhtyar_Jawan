import { ClipboardCheck, Download, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/Button";
import TutorMarkdown from "@/components/ui/TutorMarkdown";

type Props = {
  text: string;
  intent: string | null;
  evidenceSufficient: boolean;
  onExport: () => void;
  onQuiz: () => void;
};

export default function AnswerCard({ text, intent, evidenceSufficient, onExport, onQuiz }: Props) {
  return (
    <article className="rounded-2xl border-2 border-brand-900 bg-white shadow-[6px_6px_0_0_rgba(24,21,18,0.9)]">
      <header className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-brand-100 px-5 py-4">
        <div className="flex items-center gap-3">
          <h2 className="display text-2xl">Your lesson</h2>
          {intent ? (
            <span className="rounded-full bg-brand-100 px-3 py-1 text-[11px] font-extrabold capitalize text-brand-700">{intent.replace(/_/g, " ")}</span>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" variant="outline" onClick={onQuiz} className="!px-4 !py-2.5">
            <ClipboardCheck className="h-4 w-4" />
            Test myself
          </Button>
          <Button type="button" variant="outline" onClick={onExport} className="!px-4 !py-2.5">
            <Download className="h-4 w-4" />
            Pocket card
          </Button>
        </div>
      </header>

      <div className="space-y-4 px-5 py-6">
        {!evidenceSufficient && (
          <p className="flex items-start gap-2 rounded-xl border-2 border-spark-400 bg-spark-300/30 px-4 py-3 text-sm text-brand-800">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            The curriculum does not cover this well enough, so the tutor is being careful rather than guessing. Try rephrasing your question or asking about a related topic.
          </p>
        )}
        <TutorMarkdown>{text}</TutorMarkdown>
      </div>
    </article>
  );
}
