"use client";

import { ArrowRight } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import { ButtonLink } from "@/components/ui/Button";
import HeroEngine from "@/components/landing/HeroEngine";
import { hero } from "@/components/landing/content";

export default function HeroSection() {
  const { isLoading, isLoggedIn } = useAuth();
  const startHref = isLoggedIn ? "/dashboard" : "/register";
  const { pick, arrow, t } = useLanguage();
  return (
    <section className="paper-grid grid min-h-[calc(100svh-68px)] items-center gap-8 px-4 py-8 sm:px-8 lg:grid-cols-12">
      <div className="lg:col-span-5">
        <h1 className="rise-in text-[11vw] sm:text-6xl xl:text-7xl">
          <span className="display block">{pick(hero.top)}</span>
          <span className="serif block leading-[0.95] text-spark-600">{pick(hero.accent)}</span>
        </h1>
        <p className="rise-in rise-in-1 mt-5 max-w-md text-base leading-relaxed text-brand-700">{pick(hero.body)}</p>
        {!isLoading && (
          <ButtonLink href={startHref} className="rise-in rise-in-2 mt-7">
            {pick(hero.cta)}
            <ArrowRight className={arrow} />
          </ButtonLink>
        )}
        <p className="mt-6 flex items-center gap-2.5 text-[11px] font-extrabold uppercase tracking-[0.16em] text-brand-500">
          <span className="h-2.5 w-2.5 shrink-0 animate-ping rounded-full bg-spark-500" />
          {t("Tap any part of the engine to ask Ustaad", "استاد سے پوچھنے کے لیے انجن کا کوئی پرزہ دبائیں", "Ustaad se poochne ke liye engine ka koi purza dabayein")}
        </p>
      </div>
      <div className="rise-in rise-in-2 min-w-0 lg:col-span-7">
        <HeroEngine />
      </div>
    </section>
  );
}
