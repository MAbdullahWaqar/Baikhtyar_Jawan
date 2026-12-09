"use client";

import { ArrowRight } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import { ButtonLink } from "@/components/ui/Button";
import { cta } from "@/components/landing/content";

export default function CtaSection() {
  const { isLoading, isLoggedIn } = useAuth();
  const startHref = isLoggedIn ? "/dashboard" : "/register";
  const { pick, arrow } = useLanguage();
  return (
    <section className="px-4 pb-10 sm:px-10">
      <Reveal className="relative mx-auto max-w-7xl overflow-hidden rounded-3xl bg-spark-400 px-6 py-16 text-center text-brand-900 sm:py-20">
        <h2 className="display mx-auto max-w-4xl text-4xl sm:text-6xl">{pick(cta.heading)}</h2>
        <p className="mx-auto mt-5 max-w-xl text-lg font-medium">{pick(cta.body)}</p>
        {!isLoading && (
          <ButtonLink href={startHref} variant="dark" className="mt-8">
            {pick(cta.button)}
            <ArrowRight className={arrow} />
          </ButtonLink>
        )}
      </Reveal>
    </section>
  );
}
