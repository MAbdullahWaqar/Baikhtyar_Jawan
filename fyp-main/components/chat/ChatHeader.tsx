"use client";

import { History } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";
import { formatDay } from "@/components/chat/dayLabels";
import UstaadAvatar from "@/components/chat/UstaadAvatar";

type Props = { dateKey: string; onToggleHistory: () => void };

export default function ChatHeader({ dateKey, onToggleHistory }: Props) {
  const { t, pick, language } = useLanguage();
  return (
    <header className="ink-grid flex items-center gap-4 px-5 py-4 text-[#f6f1e8] sm:px-7">
      <UstaadAvatar size="md" online />
      <div className="min-w-0 flex-1">
        <h1 className="display text-xl leading-tight sm:text-3xl">{pick(BRAND.chatWithTutor)}</h1>
        <p className="mt-1 truncate text-xs font-medium text-brand-200 sm:text-sm">
          {t("Virtual auto electrician instructor", "ورچوئل آٹو الیکٹریشن انسٹرکٹر", "Virtual auto electrician instructor")}
        </p>
      </div>
      <span className="hidden rounded-full border border-white/20 bg-white/10 px-3 py-1.5 text-xs font-extrabold tabular-nums sm:inline-block" dir="ltr">
        {formatDay(dateKey, language)}
      </span>
      <button
        type="button"
        onClick={onToggleHistory}
        className="inline-flex h-10 items-center gap-2 rounded-lg border border-white/25 px-3 text-xs font-extrabold uppercase tracking-wide transition hover:bg-white/10 lg:hidden"
        aria-label={t("Chat history", "چیٹ تاریخ", "Chat ki tareekh")}
      >
        <History className="h-4 w-4" />
      </button>
    </header>
  );
}
