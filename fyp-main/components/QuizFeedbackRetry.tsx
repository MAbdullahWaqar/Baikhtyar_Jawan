"use client";

import { useState } from "react";
import { TranslationRetry } from "@/components/TranslationRetry";
import { useAuth } from "@/contexts/AuthContext";
import { learnerFetch } from "@/lib/backendUrl";
import type { UILanguage } from "@/lib/uiLanguage";

export type JudgeResult = { marks: number; suggestion: string };
export type QuizFeedback = {
  judgeResults?: JudgeResult[] | null;
  replyLanguage?: UILanguage;
  translationPending?: boolean;
};

export function QuizFeedbackRetry({ course, title, language, onFeedback }: {
  course: string;
  title: string;
  language: UILanguage;
  onFeedback: (feedback: QuizFeedback) => void;
}) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);

  async function retry() {
    setBusy(true);
    try {
      const response = await learnerFetch("/api/quiz/status", user, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ course, subtopicName: title, localize: true }),
      });
      if (response.ok) {
        const data = await response.json();
        if (data.attempted) onFeedback(data.submission);
      }
    } catch {
      // Keep the marks and the retry control visible.
    } finally {
      setBusy(false);
    }
  }

  return <TranslationRetry language={language} busy={busy} onRetry={() => void retry()} />;
}
