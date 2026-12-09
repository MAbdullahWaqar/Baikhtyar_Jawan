"use client";

import { useLanguageContext } from "@/contexts/LanguageContext";
import { pickText, type Text3 } from "@/lib/i18n/text";

export type { Text3 };

/** The site language and the helpers every page needs for it. */
export function useLanguage() {
  const { language, setLanguage } = useLanguageContext();
  const urdu = language === "urdu";
  const roman = language === "roman_urdu";
  /** All three languages are required, so a missing Roman Urdu string fails type-checking. */
  const t = (en: string, ur: string, ru: string) => (urdu ? ur : roman ? ru : en);
  const pick = (text: Text3) => pickText(text, language);
  /** Mirrors a forward arrow icon for right-to-left layouts. */
  const arrow = `h-4 w-4 transition-transform group-hover:translate-x-0.5 ${urdu ? "rotate-180 group-hover:-translate-x-0.5" : ""}`;
  return { language, setLanguage, urdu, roman, t, pick, arrow };
}
