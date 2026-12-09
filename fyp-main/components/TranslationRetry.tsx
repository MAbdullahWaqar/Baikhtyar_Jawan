import type { UILanguage } from "@/lib/uiLanguage";

const copy = {
  english: { pending: "Translation is unavailable.", retry: "Retry translation", working: "Translating…" },
  urdu: { pending: "ترجمہ دستیاب نہیں ہے۔", retry: "ترجمہ دوبارہ کریں", working: "ترجمہ ہو رہا ہے…" },
  roman_urdu: { pending: "Tarjuma dastiyab nahin hai.", retry: "Tarjuma dobara karein", working: "Tarjuma ho raha hai…" },
} satisfies Record<UILanguage, { pending: string; retry: string; working: string }>;

export function TranslationRetry({ language, onRetry, busy = false, disabled = false }: {
  language: UILanguage;
  onRetry: () => void;
  busy?: boolean;
  disabled?: boolean;
}) {
  const message = copy[language];
  return (
    <div dir={language === "urdu" ? "rtl" : "ltr"} className={language === "urdu" ? "urdu-text" : undefined}>
      <p role="status" className="text-sm text-stone-700">{busy ? message.working : message.pending}</p>
      <button type="button" onClick={onRetry} disabled={busy || disabled}
        className="text-sm font-semibold text-[#514943] underline underline-offset-4 disabled:opacity-50">
        {message.retry}
      </button>
    </div>
  );
}
