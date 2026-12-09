import type { Text3 } from "@/lib/i18n/text";

/** Learner level names as shown to people. The backend stores easy / intermediate / advanced. */
const LEVELS: Record<string, Text3> = {
  easy: { en: "Beginner", ur: "ابتدائی", ru: "Ibtidai" },
  intermediate: { en: "Intermediate", ur: "درمیانی", ru: "Darmiyani" },
  advanced: { en: "Advanced", ur: "اعلیٰ", ru: "Aala" },
};

export function levelText(level: string | null | undefined): Text3 {
  const key = (level || "easy").toLowerCase();
  return LEVELS[key === "hard" ? "advanced" : key] ?? LEVELS.easy;
}
