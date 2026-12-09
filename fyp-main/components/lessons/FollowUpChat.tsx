"use client";

import { useEffect, useRef } from "react";
import { MessageCircle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { fieldControl } from "@/components/forms/fields";
import TutorMarkdown from "@/components/ui/TutorMarkdown";
import type { FollowUpItem } from "@/components/lessons/types";

type Props = {
  items: FollowUpItem[];
  loading: boolean;
  query: string;
  onQueryChange: (value: string) => void;
  onSend: () => void;
};

export default function FollowUpChat({ items, loading, query, onQueryChange, onSend }: Props) {
  const listRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = listRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [items, loading]);

  return (
    <section className="rounded-2xl border-2 border-brand-900 bg-white">
      <div className="border-b-2 border-brand-100 px-5 py-4">
        <h3 className="display text-2xl">Ask a follow-up</h3>
        <p className="mt-1 text-sm text-brand-500">Report a multimeter reading or ask anything else about this lesson.</p>
      </div>

      {items.length > 0 && (
        <div ref={listRef} className="max-h-[28rem] space-y-4 overflow-y-auto bg-brand-50/60 px-4 py-4">
          {items.map((item, index) => (
            <div key={index} className="space-y-2">
              <div className="flex justify-end">
                <p className="max-w-[88%] whitespace-pre-wrap rounded-2xl rounded-br-sm bg-brand-900 px-4 py-2.5 text-sm text-[#f6f1e8]">{item.question}</p>
              </div>
              <div className="max-w-[92%] rounded-2xl rounded-bl-sm border-2 border-brand-200 bg-white px-4 py-3">
                <p className="mb-1 text-[10px] font-extrabold uppercase tracking-[0.14em] text-spark-600">Your tutor</p>
                {item.pending ? (
                  <p className="flex items-center gap-2 text-sm text-brand-500">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" /> Thinking…
                  </p>
                ) : (
                  <TutorMarkdown className="!text-sm">{item.answer}</TutorMarkdown>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-3 p-4">
        <textarea
          rows={2}
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
          disabled={loading}
          className={`${fieldControl} resize-none !text-sm`}
          placeholder="Type your question or reading, e.g. “Battery 12.1V dikha rahi hai”"
        />
        <Button type="button" variant="dark" disabled={loading || !query.trim()} onClick={onSend} className="w-full">
          <MessageCircle className="h-4 w-4" />
          {loading ? "Answering…" : "Send"}
        </Button>
      </div>
    </section>
  );
}
