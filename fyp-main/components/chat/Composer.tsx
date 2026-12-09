"use client";

import { useEffect, useRef } from "react";
import { ArrowUp, Loader2 } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";

type Props = {
  value: string;
  onChange: (value: string) => void;
  onSend: () => void;
  busy: boolean;
  sending: boolean;
  error: string;
  /** Changing this focuses the box, e.g. after a starter question fills it. */
  focusSignal: number;
};

export default function Composer({ value, onChange, onSend, busy, sending, error, focusSignal }: Props) {
  const { t } = useLanguage();
  const box = useRef<HTMLTextAreaElement>(null);

  // Grow with the text, up to about six lines, then scroll.
  useEffect(() => {
    const el = box.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 168)}px`;
  }, [value]);

  useEffect(() => {
    if (focusSignal) box.current?.focus();
  }, [focusSignal]);

  return (
    <footer className="border-t-2 border-brand-100 bg-white px-4 pb-4 pt-3 sm:px-6">
      {error ? (
        <p role="alert" className="mb-2 rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm font-medium text-red-800">
          {error}
        </p>
      ) : null}
      <div className="flex items-end gap-2 rounded-2xl border-2 border-brand-900 bg-brand-50 p-2 transition focus-within:ring-4 focus-within:ring-spark-400/30">
        <textarea
          ref={box}
          rows={1}
          value={value}
          disabled={busy}
          onChange={(e) => onChange(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              onSend();
            }
          }}
          placeholder={t("Ask Ustaad anything…", "استاد سے کچھ بھی پوچھیں…", "Ustaad se kuch bhi poochein…")}
          className="max-h-[168px] min-h-[44px] flex-1 resize-none bg-transparent px-3 py-2.5 text-base outline-none placeholder:text-brand-400 disabled:opacity-60"
        />
        <button
          type="button"
          onClick={onSend}
          disabled={busy || !value.trim()}
          aria-label={t("Send", "بھیجیں", "Bhejein")}
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-spark-400 text-brand-900 transition hover:bg-spark-300 disabled:bg-brand-200 disabled:text-brand-400"
        >
          {sending ? <Loader2 className="h-5 w-5 animate-spin" /> : <ArrowUp className="h-5 w-5" strokeWidth={2.6} />}
        </button>
      </div>
      <p className="mt-2 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-1 text-[11px] text-brand-400">
        <span>{t("Enter to send · Shift+Enter for a new line", "بھیجنے کے لیے Enter · نئی لائن کے لیے Shift+Enter", "Bhejne ke liye Enter · Nayi line ke liye Shift+Enter")}</span>
        <span>{t("Ustaad is AI and can make mistakes. Follow workshop safety rules.", "استاد اے آئی ہے اور غلطی کر سکتا ہے۔ ورکشاپ کے حفاظتی اصولوں پر عمل کریں۔", "Ustaad AI hai aur ghalti kar sakta hai. Workshop ke hifazati usoolon par amal karein.")}</span>
      </p>
    </footer>
  );
}
