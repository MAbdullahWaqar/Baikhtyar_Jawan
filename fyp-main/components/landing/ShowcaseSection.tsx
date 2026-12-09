"use client";

import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import { showcase } from "@/components/landing/content";

export default function ShowcaseSection() {
  const { pick } = useLanguage();
  return (
    <section className="px-4 py-16 sm:px-10">
      <Reveal className="group relative mx-auto max-w-7xl overflow-hidden rounded-3xl border-2 border-brand-900">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/images/image1.png" alt={showcase.alt} className="h-auto w-full object-contain transition duration-700 group-hover:scale-[1.03]" />
        <div className="absolute inset-0 flex items-end bg-gradient-to-t from-brand-900/90 via-brand-900/30 to-transparent opacity-0 transition-opacity duration-500 group-hover:opacity-100">
          <div className="max-w-2xl p-6 text-[#f6f1e8] sm:p-10">
            <h3 className="display text-3xl sm:text-5xl">{pick(showcase.title)}</h3>
            <p className="mt-3 text-sm leading-relaxed text-brand-100 sm:text-base">{pick(showcase.body)}</p>
          </div>
        </div>
      </Reveal>
    </section>
  );
}
