"use client";

import { useLanguage } from "@/hooks/useLanguage";
import UstaadAvatar from "@/components/chat/UstaadAvatar";

export default function TypingIndicator() {
  const { t } = useLanguage();
  return (
    <div className="flex items-end gap-3" role="status" aria-live="polite">
      <UstaadAvatar size="sm" />
      <div className="flex items-center gap-3 rounded-2xl rounded-es-sm border-2 border-brand-200 bg-white px-4 py-3 shadow-sm">
        <span className="flex items-center gap-1" aria-hidden="true">
          <i className="typing-dot" />
          <i className="typing-dot" />
          <i className="typing-dot" />
        </span>
        <span className="text-sm font-medium text-brand-500">{t("Ustaad is thinking…", "استاد سوچ رہا ہے…", "Ustaad soch raha hai…")}</span>
      </div>
    </div>
  );
}
