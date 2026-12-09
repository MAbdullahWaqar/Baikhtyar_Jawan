"use client";

import { SpeakButton } from "@/components/SpeakButton";
import { TranslationRetry } from "@/components/TranslationRetry";
import TutorMarkdown from "@/components/ui/TutorMarkdown";
import { useLanguage } from "@/hooks/useLanguage";
import { normalizeLanguage } from "@/lib/uiLanguage";
import { formatTime } from "@/components/chat/dayLabels";
import ResourceCards from "@/components/chat/ResourceCards";
import UstaadAvatar from "@/components/chat/UstaadAvatar";
import type { ChatMsg } from "@/components/chat/types";

type Props = {
  message: ChatMsg;
  fallbackLanguage?: unknown;
  retrying: boolean;
  busy: boolean;
  onRetryTranslation: (turnId?: string) => void;
};

/** One message. The learner's sit on the right in dark; Ustaad's come with an avatar, resources and notes. */
export default function MessageBubble({ message: m, fallbackLanguage, retrying, busy, onRetryTranslation }: Props) {
  const { t, language: siteLanguage } = useLanguage();
  const mine = (m.role || "").toLowerCase() === "user";
  const language = normalizeLanguage((mine ? m.sourceLanguage : m.replyLanguage) ?? fallbackLanguage);
  const urduMessage = language === "urdu";
  const time = formatTime(m.at, siteLanguage);

  const body = m.translationPending ? (
    <TranslationRetry language={language} busy={retrying} disabled={busy} onRetry={() => onRetryTranslation(m.turnId)} />
  ) : mine ? (
    <p className="whitespace-pre-wrap text-base leading-relaxed">{m.content}</p>
  ) : (
    <>
      <TutorMarkdown>{m.content}</TutorMarkdown>
      {m.resources && m.resources.length > 0 ? (
        <ResourceCards
          resources={m.resources}
          label={urduMessage ? "تجویز کردہ وسائل" : language === "roman_urdu" ? "Tajweez karda zarae" : "Recommended resources"}
        />
      ) : null}
      {m.contextStatus?.resources === "unavailable" ? (
        <p className="mt-3 text-xs text-brand-500">
          {urduMessage ? "وسائل کی تلاش دستیاب نہیں تھی۔" : language === "roman_urdu" ? "Wasail ki talash dastiyab nahin thi." : "Resource search was unavailable."}
        </p>
      ) : null}
      {m.contextStatus?.memory === "unavailable" ? (
        <p className="mt-1 text-xs text-brand-500">
          {urduMessage ? "سیکھنے کی سابقہ معلومات دستیاب نہیں تھیں۔" : language === "roman_urdu" ? "Seekhne ki pichhli maloomat dastiyab nahin thi." : "Learner memory was unavailable."}
        </p>
      ) : null}
    </>
  );

  return (
    <div className={`flex items-end gap-3 ${mine ? "justify-end" : "justify-start"}`}>
      {!mine ? <UstaadAvatar size="sm" /> : null}
      <div className={`flex max-w-[88%] flex-col sm:max-w-[78%] ${mine ? "items-end" : "items-start"}`}>
        <div
          dir={mine ? "auto" : urduMessage ? "rtl" : "ltr"}
          className={`rounded-2xl px-4 py-3 shadow-sm ${urduMessage ? "urdu-text" : ""} ${
            mine
              ? "rounded-ee-sm bg-brand-900 text-[#f6f1e8]"
              : "rounded-es-sm border-2 border-brand-200 border-s-4 border-s-spark-400 bg-white text-brand-900"
          }`}
        >
          {language === "english" && !m.translationPending ? (
            <div className={`mb-1.5 flex ${mine ? "justify-start" : "justify-end"}`}>
              <SpeakButton text={m.content} lang="en-US" variant={mine ? "onPrimary" : "default"} className="!h-8 !w-8" label={t("Listen", "سنیں", "Sunein")} />
            </div>
          ) : null}
          {body}
        </div>
        {time ? <span className="mt-1 px-1 text-[11px] font-medium tabular-nums text-brand-400" dir="ltr">{time}</span> : null}
      </div>
    </div>
  );
}
