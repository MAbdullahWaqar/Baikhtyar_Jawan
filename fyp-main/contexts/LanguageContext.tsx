"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { learnerFetch } from "@/lib/backendUrl";
import { HTML_LANG } from "@/lib/i18n/text";
import { readGuestLanguage, writeGuestLanguage } from "@/lib/i18n/languageStorage";
import { DEFAULT_LANGUAGE, normalizeLanguage, type UILanguage } from "@/lib/uiLanguage";

type LanguageContextValue = {
  language: UILanguage;
  /** Changes the whole site. Signed-in learners also save it to their account. Resolves false if saving failed. */
  setLanguage: (next: UILanguage) => Promise<boolean>;
};

const LanguageContext = createContext<LanguageContextValue | null>(null);

/**
 * The site language is the signed-in learner's saved preference, otherwise the visitor's own
 * choice, otherwise Urdu. This is the single place that decides it.
 */
export function LanguageProvider({ children }: { children: ReactNode }) {
  const { user, setUser } = useAuth();
  const [guest, setGuest] = useState<UILanguage>(DEFAULT_LANGUAGE);

  useEffect(() => {
    setGuest(readGuestLanguage());
  }, []);

  const saved = typeof user?.preferredLanguage === "string" ? normalizeLanguage(user.preferredLanguage) : null;
  const language = saved ?? guest;

  useEffect(() => {
    document.documentElement.lang = HTML_LANG[language];
  }, [language]);

  const setLanguage = useCallback(
    async (next: UILanguage) => {
      setGuest(next);
      writeGuestLanguage(next);
      if (!user) return true;

      const previous = user;
      setUser({ ...user, preferredLanguage: next });
      // Learners still in onboarding cannot save yet; the onboarding form saves their choice.
      if (!user.sessionToken || user.onboardingRequired) return true;
      try {
        const res = await learnerFetch("/api/user/language", user, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ preferredLanguage: next }),
        });
        if (!res.ok) throw new Error("language not saved");
        return true;
      } catch {
        setUser(previous);
        return false;
      }
    },
    [user, setUser]
  );

  const value = useMemo(() => ({ language, setLanguage }), [language, setLanguage]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguageContext(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) throw new Error("useLanguageContext must be used within LanguageProvider");
  return ctx;
}
