"use client";

import { ArrowRight } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import { ButtonLink } from "@/components/ui/Button";
import HeroEngine from "@/components/landing/HeroEngine";
import { hero } from "@/components/landing/content";

export default function HeroSection() {
  const { isLoading } = useAuth();
  const { pick, arrow } = useLanguage();
  return (
    <section className="paper-grid grid min-h-[calc(100svh-68px)] items-center gap-8 px-4 py-8 sm:px-8 lg:grid-cols-12">
      <div className="lg:col-span-5">
        <h1 className="rise-in text-[11vw] sm:text-6xl xl:text-7xl">
          <span className="display block">{pick(hero.top)}</span>
          <span className="serif block leading-[0.95] text-spark-600">{pick(hero.accent)}</span>
        </h1>
        <p className="rise-in rise-in-1 mt-5 max-w-md text-base leading-relaxed text-brand-700">{pick(hero.body)}</p>
        {!isLoading && (
          <ButtonLink href="/course1" className="rise-in rise-in-2 mt-7">
            {pick(hero.cta)}
            <ArrowRight className={arrow} />
          </ButtonLink>
        )}
      </div>
      <div className="rise-in rise-in-2 min-w-0 lg:col-span-7">
        <HeroEngine />
      </div>
    </section>
  );
}
