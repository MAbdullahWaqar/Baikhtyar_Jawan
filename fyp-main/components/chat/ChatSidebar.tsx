"use client";

import { Plus } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";
import { dayGroup, formatDay, type DayGroup } from "@/components/chat/dayLabels";
import type { SessionRow } from "@/components/chat/types";

type Props = {
  sessions: SessionRow[];
  loading: boolean;
  selectedDateKey: string;
  todayKey: string;
  busy: boolean;
  onSelect: (dateKey: string) => void;
  onToday: () => void;
};

export default function ChatSidebar({ sessions, loading, selectedDateKey, todayKey, busy, onSelect, onToday }: Props) {
  const { t, language } = useLanguage();

  const labels: Record<DayGroup, string> = {
    today: t("Today", "آج", "Aaj"),
    yesterday: t("Yesterday", "کل", "Kal"),
    earlier: t("Earlier", "پہلے کے دن", "Pehle ke din"),
  };
  const groups = (["today", "yesterday", "earlier"] as DayGroup[])
    .map((group) => ({ group, items: sessions.filter((s) => dayGroup(s.dateKey, todayKey) === group) }))
    .filter((g) => g.items.length > 0);

  return (
    <aside className="flex h-full min-h-0 flex-col rounded-2xl border-2 border-brand-900 bg-white">
      <div className="border-b-2 border-brand-100 p-4">
        <h2 className="display text-xl">{t("Chat history", "چیٹ تاریخ", "Chat ki tareekh")}</h2>
        <button
          type="button"
          disabled={busy}
          onClick={onToday}
          className="mt-3 inline-flex w-full items-center justify-center gap-2 rounded-lg bg-spark-400 px-4 py-2.5 text-xs font-extrabold uppercase tracking-[0.06em] text-brand-900 transition hover:bg-spark-300 disabled:opacity-60"
        >
          <Plus className="h-4 w-4" />
          {t("Today's chat", "آج کی چیٹ", "Aaj ki chat")}
        </button>
        <p className="mt-3 text-xs leading-relaxed text-brand-500">
          {t(
            "Each calendar day is its own chat. Pick a past day or continue today’s conversation.",
            "ہر کیلینڈر دن الگ سیشن۔ پرانے دن منتخب کریں یا آج کی بات چیت جاری رکھیں۔",
            "Har calendar din alag chat hai. Purana din chunein ya aaj ki baat-cheet jari rakhein."
          )}
        </p>
      </div>

      <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-3">
        {loading ? (
          <div className="animate-pulse space-y-2" aria-hidden="true">
            {[1, 2, 3].map((i) => (
              <div key={i} className="h-14 rounded-xl bg-brand-100" />
            ))}
          </div>
        ) : sessions.length === 0 ? (
          <p className="px-2 py-6 text-center text-sm text-brand-400">{t("No sessions yet", "ابھی تک کوئی سیشن نہیں", "Abhi tak koi session nahin")}</p>
        ) : (
          groups.map(({ group, items }) => (
            <section key={group}>
              <h3 className="mb-2 px-1 text-[10px] font-extrabold uppercase tracking-[0.18em] text-brand-400">{labels[group]}</h3>
              <ul className="space-y-1.5">
                {items.map((s) => {
                  const active = s.dateKey === selectedDateKey;
                  return (
                    <li key={s.dateKey}>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => onSelect(s.dateKey)}
                        aria-current={active ? "true" : undefined}
                        className={`group relative flex w-full flex-col rounded-xl border-2 px-3.5 py-2.5 text-start transition ${
                          active ? "border-brand-900 bg-spark-300/25" : "border-transparent bg-brand-50 hover:border-brand-300"
                        }`}
                      >
                        {active ? <span className="absolute inset-y-2 start-0 w-1 rounded-full bg-spark-500" aria-hidden="true" /> : null}
                        <span className="flex items-center justify-between gap-2 text-sm font-extrabold">
                          <span dir="ltr">{formatDay(s.dateKey, language)}</span>
                          <span className="rounded-full bg-brand-900 px-2 py-0.5 text-[10px] font-extrabold tabular-nums text-spark-400">{s.messageCount}</span>
                        </span>
                        <span className="mt-0.5 truncate text-xs text-brand-500">
                          {s.preview || t(`${s.messageCount} messages`, `${s.messageCount} پیغامات`, `${s.messageCount} paighamat`)}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))
        )}
      </div>
    </aside>
  );
}
