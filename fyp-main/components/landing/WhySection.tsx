"use client";

import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import { why } from "@/components/landing/content";

export default function WhySection() {
  const { pick } = useLanguage();
  return (
    <section className="ink-grid px-5 py-20 text-[#f6f1e8] sm:px-10">
      <div className="mx-auto max-w-7xl">
        <Reveal>
          <SectionHeading tone="dark" top={pick(why.heading)} />
        </Reveal>
        <div className="mt-12 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {why.items.map((item, i) => (
            <Reveal key={item.title.en} delay={i * 90} className="h-full">
              <div className="notch group flex h-full flex-col rounded-xl border border-white/15 bg-white/[0.04] p-6 transition-colors duration-300 hover:bg-spark-400 hover:text-brand-900">
                <span className="serif text-3xl text-spark-400 group-hover:text-brand-900">{String(i + 1).padStart(2, "0")}</span>
                <h3 className="display mt-4 text-2xl leading-none">{pick(item.title)}</h3>
                <p className="mt-4 text-sm leading-relaxed opacity-80">{pick(item.body)}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}
