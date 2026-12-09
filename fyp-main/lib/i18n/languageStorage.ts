import { DEFAULT_LANGUAGE, normalizeLanguage, type UILanguage } from "@/lib/uiLanguage";

const KEY = "automaahir_language";

/** The language a visitor chose before signing in (or ever); Urdu until they choose. */
export function readGuestLanguage(): UILanguage {
  try {
    const stored = localStorage.getItem(KEY);
    return stored ? normalizeLanguage(stored) : DEFAULT_LANGUAGE;
  } catch {
    return DEFAULT_LANGUAGE;
  }
}

export function writeGuestLanguage(language: UILanguage): void {
  try {
    localStorage.setItem(KEY, language);
  } catch {
    /* storage unavailable: the choice just lasts for this visit */
  }
}
