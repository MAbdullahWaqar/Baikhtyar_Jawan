"use client";

import { useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { LANGUAGE_OPTIONS } from "@/lib/uiLanguage";

/** Three-way language control shown on every page; the whole site follows the choice. */
export default function LanguageSwitch({ tone = "light", className = "" }: { tone?: "light" | "dark"; className?: string }) {
  const { language, setLanguage, t } = useLanguage();
  const [failed, setFailed] = useState(false);

  const shell = tone === "dark" ? "border-white/25 bg-white/10" : "border-brand-900 bg-white";
  return (
    <div className={className} dir="ltr">
      <div role="radiogroup" aria-label={t("Language", "زبان", "Zaban")} className={`inline-flex rounded-lg border-2 p-0.5 ${shell}`}>
        {LANGUAGE_OPTIONS.map((option) => {
          const on = option.value === language;
          return (
            <button
              key={option.value}
              type="button"
              role="radio"
              aria-checked={on}
              onClick={async () => setFailed(!(await setLanguage(option.value)))}
              className={`rounded-md px-2.5 py-1.5 text-[11px] font-extrabold transition ${
                on
                  ? "bg-spark-400 text-brand-900"
                  : tone === "dark"
                    ? "text-[#f6f1e8] hover:bg-white/10"
                    : "text-brand-600 hover:bg-brand-100"
              }`}
            >
              {option.label}
            </button>
          );
        })}
      </div>
      {failed ? (
        <p role="alert" className="mt-1 text-[11px] font-medium text-red-700">
          {t("Could not save your language. Please try again.", "آپ کی زبان محفوظ نہیں ہو سکی۔ دوبارہ کوشش کریں۔", "Aap ki zaban mehfooz nahin ho saki. Dobara koshish karein.")}
        </p>
      ) : null}
    </div>
  );
}
