"use client";

import { useAuth } from "@/contexts/AuthContext";
import { isUrdu } from "@/lib/uiLanguage";

export type Bilingual = { en: string; ur: string };

/** The signed-in learner's display language and the helpers every page needs for it. */
export function useLanguage() {
  const { user } = useAuth();
  const urdu = isUrdu((user as { preferredLanguage?: string } | null)?.preferredLanguage);
  const t = (en: string, ur: string) => (urdu ? ur : en);
  const pick = (text: Bilingual) => (urdu ? text.ur : text.en);
  /** Mirrors a forward arrow icon for right-to-left layouts. */
  const arrow = `h-4 w-4 transition-transform group-hover:translate-x-0.5 ${urdu ? "rotate-180 group-hover:-translate-x-0.5" : ""}`;
  return { urdu, t, pick, arrow };
}
