"use client";

import Link from "next/link";
import LogoMark from "@/app/components/LogoMark";
import { useState, type ComponentType, type ReactNode } from "react";
import { ArrowLeft, Eye, EyeOff, Gauge, Languages, Library, MessageCircle } from "lucide-react";

/**
 * Shared frame for the sign-in and sign-up screens: a brand panel on the left
 * (hidden on small screens) and the form on the right.
 */
export function AuthShell({
  children,
  urdu = false,
  rightTop,
  headline,
  subline,
}: {
  children: ReactNode;
  urdu?: boolean;
  rightTop?: ReactNode;
  headline: ReactNode;
  subline: string;
}) {
  const t = (en: string, ur: string) => (urdu ? ur : en);
  const points = [
    { icon: Gauge, text: t("Lessons that adapt to your level", "آپ کی سطح کے مطابق ڈھلنے والے اسباق") },
    { icon: Languages, text: t("A tutor that answers in your language", "آپ کی زبان میں جواب دینے والا ٹیوٹر") },
    { icon: Library, text: t("Videos, articles & PDFs picked for you", "آپ کے لیے منتخب ویڈیوز، مضامین اور PDF") },
  ];

  return (
    <div className={`grid min-h-screen bg-white text-stone-900 lg:grid-cols-[1.05fr_1fr] ${urdu ? "urdu-text" : ""}`}>
      {/* ───────── Brand panel ───────── */}
      <aside className="relative hidden overflow-hidden bg-brand-900 text-white lg:flex lg:flex-col lg:justify-between lg:p-12 xl:p-16">
        <img
          src="/images/image1.png"
          alt=""
          aria-hidden="true"
          className="absolute inset-0 h-full w-full object-cover opacity-25 mix-blend-luminosity"
        />
        <div className="absolute inset-0 bg-gradient-to-br from-brand-900/95 via-brand-900/80 to-brand-700/70" aria-hidden="true" />
        <div className="absolute -left-24 -top-24 h-96 w-96 rounded-full bg-spark-500/25 blur-3xl" aria-hidden="true" />
        <div className="absolute -bottom-32 -right-24 h-[28rem] w-[28rem] rounded-full bg-brand-400/25 blur-3xl" aria-hidden="true" />

        {/* circuit lines */}
        <svg className="absolute inset-0 h-full w-full" viewBox="0 0 600 900" preserveAspectRatio="xMidYMid slice" fill="none" aria-hidden="true">
          <g stroke="white" strokeOpacity="0.14" strokeWidth="1.5">
            <path className="draw-line" d="M-20 700 H140 L190 650 H360 L410 700 H620" />
            <path className="draw-line" d="M-20 560 H90 L140 610 H300 L350 560 H620" style={{ animationDelay: "0.6s" }} />
            <path className="draw-line" d="M420 -20 V120 L470 170 V330 L420 380 V620" style={{ animationDelay: "1.1s" }} />
          </g>
          <g fill="#f59e0b">
            <circle cx="190" cy="650" r="4" opacity="0.9" />
            <circle cx="410" cy="700" r="4" opacity="0.9" />
            <circle cx="140" cy="610" r="4" opacity="0.7" />
            <circle cx="470" cy="170" r="4" opacity="0.9" />
            <circle cx="420" cy="380" r="4" opacity="0.7" />
          </g>
        </svg>

        <div className="relative">
          <Link href="/" className="inline-flex items-center gap-2.5" aria-label="Teachus home">
            <LogoMark size={38} className="shrink-0" />
            <span className="text-xl font-bold tracking-tight">Teachus</span>
          </Link>
        </div>

        <div className="relative max-w-lg">
          <h2 className="text-4xl font-bold leading-[1.1] tracking-tight xl:text-5xl">{headline}</h2>
          <p className="mt-5 text-lg leading-relaxed text-stone-300">{subline}</p>
          <ul className="mt-9 space-y-4">
            {points.map((p) => (
              <li key={p.text} className="flex items-center gap-3.5">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/15 backdrop-blur">
                  <p.icon className="h-[18px] w-[18px] text-spark-400" />
                </span>
                <span className="text-[15px] text-stone-200">{p.text}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* floating product glimpse */}
        <div className="relative h-44" dir="ltr">
          <div className="float-slow absolute bottom-0 left-0 w-72 rounded-2xl border border-white/15 bg-white/10 p-4 shadow-2xl backdrop-blur-md">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-white">Your level</span>
              <span className="rounded-full bg-spark-500/20 px-2 py-0.5 font-semibold text-spark-300">Intermediate</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-white/15">
              <div className="bar-grow h-full w-[62%] rounded-full bg-gradient-to-r from-brand-300 to-spark-400" />
            </div>
            <p className="mt-2.5 text-[11px] text-stone-300">Almost at Advanced. Keep going.</p>
          </div>
          <div className="float-slower absolute bottom-10 right-0 flex max-w-[15rem] items-start gap-2.5 rounded-2xl rounded-bl-sm border border-white/15 bg-white/10 p-3.5 shadow-2xl backdrop-blur-md">
            <span className="relative mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-spark-500">
              <span className="pulse-ring absolute inset-0 rounded-lg bg-spark-400/50" />
              <MessageCircle className="relative h-4 w-4 text-brand-900" />
            </span>
            <p className="text-xs leading-relaxed text-stone-100">Start with the battery voltage, then check the starter supply.</p>
          </div>
        </div>
      </aside>

      {/* ───────── Form panel ───────── */}
      <main className="relative flex min-h-screen flex-col bg-white">
        <div className="flex items-center justify-between gap-3 px-6 py-5 sm:px-10">
          <Link href="/" className="inline-flex items-center gap-2.5 lg:hidden" aria-label="Teachus home">
            <LogoMark size={38} className="shrink-0" />
            <span className="text-lg font-bold tracking-tight text-brand-900">Teachus</span>
          </Link>
          <Link
            href="/"
            className="hidden items-center gap-1.5 text-sm font-medium text-stone-500 transition hover:text-brand-700 lg:inline-flex"
          >
            <ArrowLeft className={`h-4 w-4 ${urdu ? "rotate-180" : ""}`} />
            {t("Back to home", "ہوم پر واپس")}
          </Link>
          <div className="flex items-center">{rightTop}</div>
        </div>

        <div className="flex flex-1 items-center justify-center px-6 pb-14 pt-2 sm:px-10">
          <div className="rise-in w-full max-w-md">{children}</div>
        </div>
      </main>
    </div>
  );
}

type FieldProps = {
  label: string;
  icon: ComponentType<{ className?: string }>;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "email" | "password" | "tel";
  placeholder?: string;
  hint?: string;
  error?: string;
  autoComplete?: string;
  inputMode?: "text" | "numeric" | "tel" | "email";
  maxLength?: number;
  rtl?: boolean;
};

/** One labelled input with a leading icon. Password fields get a show/hide toggle. */
export function AuthField({
  label,
  icon: Icon,
  value,
  onChange,
  type = "text",
  placeholder,
  hint,
  error,
  autoComplete,
  inputMode,
  maxLength,
  rtl,
}: FieldProps) {
  const [shown, setShown] = useState(false);
  const isPassword = type === "password";
  const id = `f-${label.replace(/\W+/g, "-").toLowerCase()}`;
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-stone-700">
        {label}
      </label>
      <div
        className={`group flex h-12 items-center gap-3 rounded-xl border bg-white px-3.5 shadow-sm transition focus-within:ring-4 ${
          error
            ? "border-rose-300 focus-within:border-rose-400 focus-within:ring-rose-100"
            : "border-stone-200 hover:border-stone-300 focus-within:border-brand-500 focus-within:ring-brand-100"
        }`}
      >
        <Icon className="h-[18px] w-[18px] shrink-0 text-stone-400 transition group-focus-within:text-brand-600" />
        <input
          id={id}
          type={isPassword && shown ? "text" : type}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          autoComplete={autoComplete}
          inputMode={inputMode}
          maxLength={maxLength}
          dir={rtl ? "rtl" : undefined}
          aria-invalid={error ? true : undefined}
          className="h-full min-w-0 flex-1 border-0 bg-transparent text-[15px] text-stone-900 placeholder:text-stone-400 focus:outline-none"
        />
        {isPassword && (
          <button
            type="button"
            onClick={() => setShown((v) => !v)}
            aria-label={shown ? "Hide password" : "Show password"}
            className="shrink-0 rounded-md p-1 text-stone-400 transition hover:text-brand-700"
          >
            {shown ? <EyeOff className="h-[18px] w-[18px]" /> : <Eye className="h-[18px] w-[18px]" />}
          </button>
        )}
      </div>
      {error ? <p className="mt-1.5 text-xs font-medium text-rose-600">{error}</p> : hint ? <p className="mt-1.5 text-xs text-stone-400">{hint}</p> : null}
    </div>
  );
}

export function PrimaryButton({
  children,
  loading,
  type = "submit",
  onClick,
}: {
  children: ReactNode;
  loading?: boolean;
  type?: "submit" | "button";
  onClick?: () => void;
}) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={loading}
      className="group relative flex h-12 w-full items-center justify-center gap-2 overflow-hidden rounded-xl bg-gradient-to-r from-brand-800 to-brand-700 text-[15px] font-semibold text-white shadow-lg shadow-brand-900/25 transition hover:shadow-xl hover:shadow-brand-900/30 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-70"
    >
      <span className="pointer-events-none absolute inset-0 -translate-x-full bg-gradient-to-r from-transparent via-white/15 to-transparent transition-transform duration-700 group-hover:translate-x-full" />
      <span className="relative flex items-center gap-2">{children}</span>
    </button>
  );
}
