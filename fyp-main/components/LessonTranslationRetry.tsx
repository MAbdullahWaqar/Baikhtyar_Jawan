"use client";

import { useState } from "react";
import { TranslationRetry } from "@/components/TranslationRetry";
import { useAuth } from "@/contexts/AuthContext";
import { learnerFetch } from "@/lib/backendUrl";
import { deliverLesson, type LessonDelivery } from "@/lib/lessonDelivery";
import type { UILanguage } from "@/lib/uiLanguage";

export function LessonTranslationRetry({ course, title, topic, language, onDelivered }: {
  course: string;
  title: string;
  topic: string;
  language: UILanguage;
  onDelivered: (lesson: LessonDelivery) => void;
}) {
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);

  async function retry() {
    setBusy(true);
    try {
      const lesson = await deliverLesson(user, { course, subtopicName: title });
      onDelivered(lesson);
      if (!lesson.translationPending) {
        const response = await learnerFetch("/api/user/subtopic/status", user, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ course, subtopicName: title, topic, studied: true }),
        });
        if (response.ok) window.dispatchEvent(new Event("teachus:progress-updated"));
      }
    } catch {
      // Keep the retry control available.
    } finally {
      setBusy(false);
    }
  }

  return <TranslationRetry language={language} busy={busy} onRetry={() => void retry()} />;
}
