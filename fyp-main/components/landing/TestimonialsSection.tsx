"use client";

import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import { testimonials } from "@/components/landing/content";

export default function TestimonialsSection() {
  const { pick } = useLanguage();
  return (
    <section className="mx-auto max-w-7xl px-5 py-20 sm:px-10">
      <Reveal>
        <SectionHeading top={pick(testimonials.heading)} />
      </Reveal>
      <div className="mt-12 grid grid-cols-1 gap-6 md:grid-cols-3">
        {testimonials.items.map((item, i) => (
          <Reveal key={item.name.en} delay={i * 90} className="h-full">
            <figure className="flex h-full flex-col justify-between rounded-2xl border-2 border-brand-900 bg-white p-6 shadow-[6px_6px_0_0_rgba(24,21,18,0.9)] transition-transform duration-300 hover:-translate-y-1">
              <blockquote className="serif !normal-case text-xl leading-snug md:text-2xl">{pick(item.quote)}</blockquote>
              <figcaption className="mt-6 flex items-center gap-3">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-brand-900 text-sm font-bold text-spark-400">{item.initial}</span>
                <span>
                  <span className="block text-sm font-extrabold uppercase tracking-wide">{pick(item.name)}</span>
                  <span className="block text-xs text-brand-500">{pick(item.role)}</span>
                </span>
              </figcaption>
            </figure>
          </Reveal>
        ))}
      </div>
    </section>
  );
}
