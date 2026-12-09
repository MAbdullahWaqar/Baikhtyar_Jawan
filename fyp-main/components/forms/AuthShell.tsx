"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import Wordmark from "@/components/brand/Wordmark";
import LanguageSwitch from "@/components/layout/LanguageSwitch";
import { useLanguage } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";

type Props = {
  children: ReactNode;
  /** Left-hand panel copy. */
  headline: ReactNode;
  blurb: ReactNode;
  /** Small label above the form heading, plus the heading itself. */
  eyebrow: ReactNode;
  title: ReactNode;
  subtitle?: ReactNode;
};

/** Two-panel layout shared by login and register. */
export default function AuthShell({ children, headline, blurb, eyebrow, title, subtitle }: Props) {
  const { urdu } = useLanguage();
  return (
    <div className={`paper-grid flex min-h-screen items-center justify-center px-4 py-10 text-brand-900 sm:px-6 ${urdu ? "urdu-text" : ""}`}>
      <div className="grid w-full max-w-5xl items-stretch gap-5 lg:grid-cols-[0.85fr_1.15fr]">
        <aside className="relative hidden flex-col justify-center gap-14 overflow-hidden rounded-3xl border-[1.5px] border-spark-400 bg-brand-900 p-9 text-[#f6f1e8] lg:flex">
          <Link href="/" aria-label={`${BRAND.name} home`}>
            <Wordmark tone="light" />
          </Link>
          <div>
            <h1 className="display text-3xl [overflow-wrap:anywhere] xl:text-4xl">{headline}</h1>
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-brand-200">{blurb}</p>
          </div>
        </aside>

        <main className="rounded-3xl border-2 border-brand-900 bg-white p-6 shadow-[8px_8px_0_0_rgba(24,21,18,0.9)] sm:p-8">
          <LanguageSwitch className="mb-5 flex justify-end" />
          <Link href="/" className="mb-6 inline-block lg:hidden" aria-label={`${BRAND.name} home`}>
            <Wordmark />
          </Link>
          <p className="text-xs font-extrabold uppercase tracking-[0.18em] text-spark-600">{eyebrow}</p>
          <h2 className="display mt-2 text-4xl">{title}</h2>
          {subtitle ? <p className="mt-2 text-sm text-brand-500">{subtitle}</p> : null}
          <div className="mt-6">{children}</div>
        </main>
      </div>
    </div>
  );
}
