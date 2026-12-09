"use client";

import { useLanguage } from "@/hooks/useLanguage";
import { STARTER_QUESTIONS } from "@/components/chat/starterQuestions";
import UstaadAvatar from "@/components/chat/UstaadAvatar";

/** Greeting shown before the first message of a day, with questions to start from. */
export default function EmptyChat({ onPick }: { onPick: (question: string) => void }) {
  const { t, pick } = useLanguage();
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center px-2 py-8 text-center">
      <UstaadAvatar size="lg" />
      <h2 className="display mt-5 text-3xl sm:text-4xl">{t("Hey there !", "السلام علیکم", "Assalam o alaikum")}</h2>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-brand-600 sm:text-base">
        {t(
          "Ask anything about automotive electrics diagnostics, tools, circuits, safety. Messages for this calendar day stay in this chat.",
          "آٹو الیکٹریکل نظام، فالٹ ٹربل شوٹنگ، یا حفاظتی مشورہ — اپنا سوال درج کریں۔ اس دن کے پیغامات اسی چیٹ میں رہتے ہیں۔",
          "Auto electrical nizam, fault troubleshooting, ya hifazati mashwara — apna sawal likhein. Is din ke paighamat isi chat mein rehte hain."
        )}
      </p>
      <p className="mt-8 text-[10px] font-extrabold uppercase tracking-[0.2em] text-brand-400">{t("Try asking", "یہ پوچھ کر دیکھیں", "Yeh pooch kar dekhein")}</p>
      <ul className="mt-3 grid w-full gap-2.5 sm:grid-cols-2">
        {STARTER_QUESTIONS.map((question) => {
          const text = pick(question);
          return (
            <li key={question.en}>
              <button
                type="button"
                onClick={() => onPick(text)}
                className="h-full w-full rounded-xl border-2 border-brand-200 bg-white px-4 py-3 text-start text-sm font-medium leading-snug transition hover:-translate-y-0.5 hover:border-brand-900 hover:bg-spark-300/30"
              >
                {text}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
