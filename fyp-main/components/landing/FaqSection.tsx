"use client";

import { useState } from "react";
import { Minus, Plus } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import { faq } from "@/components/landing/content";

export default function FaqSection() {
  const [open, setOpen] = useState<number | null>(null);
  const { pick } = useLanguage();
  return (
    <section className="mx-auto max-w-5xl px-5 py-16 sm:px-10">
      <Reveal>
        <SectionHeading top={pick(faq.heading)} />
      </Reveal>
      <div className="mt-10 border-t-2 border-brand-900">
        {faq.items.map((item, index) => {
          const isOpen = open === index;
          return (
            <div key={item.q.en} className="border-b-2 border-brand-900">
              <button type="button" onClick={() => setOpen(isOpen ? null : index)} aria-expanded={isOpen} className="flex w-full items-center justify-between gap-4 py-5 text-start">
                <h3 className="text-lg font-extrabold uppercase tracking-tight sm:text-2xl">{pick(item.q)}</h3>
                <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg transition-colors ${isOpen ? "bg-spark-400" : "bg-brand-100"}`}>
                  {isOpen ? <Minus className="h-5 w-5" /> : <Plus className="h-5 w-5" />}
                </span>
              </button>
              <div className={`grid transition-all duration-300 ease-in-out ${isOpen ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
                <div className="overflow-hidden">
                  <p className="max-w-2xl pb-6 text-base leading-relaxed text-brand-600">{pick(item.a)}</p>
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
