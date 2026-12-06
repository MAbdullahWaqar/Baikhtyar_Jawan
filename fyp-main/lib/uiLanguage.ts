export type UILanguage = "english" | "urdu" | "roman_urdu";

export function normalizeLanguage(value: unknown): UILanguage {
  if (typeof value !== "string") return "english";
  const language = value.toLowerCase();
  return language === "urdu" || language === "roman_urdu" ? language : "english";
}

export function isUrdu(value: unknown): boolean {
  return normalizeLanguage(value) === "urdu";
}
