"use client";

import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import { features } from "@/components/landing/content";

export default function FeaturesSection() {
  const { pick } = useLanguage();
  return (
    <section className="mx-auto max-w-7xl px-5 py-16 sm:px-10">
      <Reveal>
        <SectionHeading top={pick(features.heading)} />
      </Reveal>
      <div className="mt-12 grid items-start gap-12 lg:grid-cols-2">
        <ol className="divide-y-2 divide-brand-900 border-y-2 border-brand-900">
          {features.items.map((item, i) => (
            <Reveal as="li" key={item.title.en} delay={i * 70} className="group flex gap-5 py-6 transition-colors hover:bg-white">
              <span className="serif pt-1 text-3xl text-spark-600">{String(i + 1).padStart(2, "0")}</span>
              <div>
                <h3 className="text-xl font-extrabold uppercase tracking-tight">{pick(item.title)}</h3>
                <p className="mt-2 text-sm leading-relaxed text-brand-600">{pick(item.body)}</p>
              </div>
            </Reveal>
          ))}
        </ol>
        <Reveal className="overflow-hidden rounded-3xl border-2 border-brand-900 lg:sticky lg:top-24">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={features.image.src} alt={features.image.alt} className="h-auto w-full object-cover transition duration-700 hover:scale-105" />
        </Reveal>
      </div>
    </section>
  );
}
