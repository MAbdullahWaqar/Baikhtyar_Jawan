/** Single source for the product name and public contact details. */
export const BRAND = {
  name: "AutoUstaad",
  /** Stacked in the wordmark: a light first half and a bold second half. */
  nameParts: ["Auto", "Ustaad"] as const,
  title: "AutoUstaad — Multilingual Personalized Vocational Training",
  description:
    "Personalized, multilingual vocational training for auto-electricians: lessons and Ustaad, an AI tutor that adapts to each learner.",
  /** The tutor persona learners talk to. */
  tutorName: { en: "Ustaad", ur: "استاد", ru: "Ustaad" },
  chatWithTutor: { en: "Chat with Ustaad", ur: "استاد سے چیٹ کریں", ru: "Ustaad se chat karein" },
} as const;
