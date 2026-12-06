import { learnerFetch } from "@/lib/backendUrl";
import { normalizeLanguage, type UILanguage } from "@/lib/uiLanguage";

export type LessonDelivery = {
  content: string;
  replyLanguage: UILanguage;
  translationPending: boolean;
};

export async function deliverLesson(
  user: { sessionToken?: string } | null,
  lesson: { course: string; subtopicName: string; topic?: string; baseContent?: string; quizQAs?: unknown[] },
): Promise<LessonDelivery> {
  const response = await learnerFetch("/api/personalize/content", user, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(lesson),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Could not prepare this lesson.");
  return {
    content: data.content || "",
    replyLanguage: normalizeLanguage(data.replyLanguage),
    translationPending: data.translationPending === true,
  };
}
