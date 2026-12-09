/** Single source for the product name and public contact details. */
export const BRAND = {
  name: "AutoMaahir",
  /** Stacked in the wordmark: a serif first half and a bold second half. */
  nameParts: ["Auto", "Maahir"] as const,
  title: "AutoMaahir — Multilingual Personalized Vocational Training",
  description:
    "Personalized, multilingual vocational training for auto-electricians: courses, assessments and an AI tutor that adapts to each learner.",
  /** What learners see where the chat assistant used to be called by a name. */
  tutorName: { en: "AI Tutor", ur: "اے آئی ٹیوٹر" },
} as const;
