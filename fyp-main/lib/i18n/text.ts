import type { UILanguage } from "@/lib/uiLanguage";

/** One piece of interface text in all three languages. All three are required on purpose. */
export type Text3 = { en: string; ur: string; ru: string };

export function pickText(text: Text3, language: UILanguage): string {
  return language === "urdu" ? text.ur : language === "roman_urdu" ? text.ru : text.en;
}

/** Value for <html lang>. */
export const HTML_LANG: Record<UILanguage, string> = {
  english: "en",
  urdu: "ur",
  roman_urdu: "ur-Latn",
};

/** Locale for dates and times. Roman Urdu is Latin script, so it uses a Latin-digit locale. */
export const DATE_LOCALE: Record<UILanguage, string> = {
  english: "en-GB",
  urdu: "ur-PK",
  roman_urdu: "en-GB",
};
