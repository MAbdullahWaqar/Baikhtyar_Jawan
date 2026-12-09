export type UILanguage = "english" | "urdu" | "roman_urdu";

/** Language shown to anyone who has not chosen one. */
export const DEFAULT_LANGUAGE: UILanguage = "urdu";

export const LANGUAGE_OPTIONS: { value: UILanguage; label: string }[] = [
  { value: "english", label: "English" },
  { value: "urdu", label: "اردو" },
  { value: "roman_urdu", label: "Roman Urdu" },
];

export function normalizeLanguage(value: unknown): UILanguage {
  if (typeof value !== "string") return DEFAULT_LANGUAGE;
  const language = value.toLowerCase();
  return language === "english" || language === "urdu" || language === "roman_urdu" ? language : DEFAULT_LANGUAGE;
}

export function isUrdu(value: unknown): boolean {
  return normalizeLanguage(value) === "urdu";
}
