"use client";

import Image from "next/image";
import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import logoTevta from "@/app/images/tevta.png";
import logoNavttc from "@/app/images/navttc.png";
import logoDaad from "@/app/images/daad.png";
import logoDfki from "@/app/images/dfki.png";
import logoMachvis from "@/app/images/machvis.png";

/** Partner logos: same files, sizes and warm-tone treatment as before. */
const warmTone = "[filter:grayscale(100%)_sepia(72%)_saturate(48%)_hue-rotate(343deg)_contrast(1.04)_brightness(1.12)]";

const logos = [
  { name: "TEVTA", src: logoTevta, size: "max-h-[4.25rem] sm:max-h-[5rem]" },
  { name: "NAVTTC", src: logoNavttc, size: "max-h-[5.75rem] sm:max-h-[6.5rem]" },
  { name: "DAAD", src: logoDaad, size: "max-h-[4.25rem] sm:max-h-[5rem]" },
  { name: "DFKI", src: logoDfki, size: "max-h-[7.5rem] sm:max-h-[8.5rem]" },
  { name: "MachVIS", src: logoMachvis, size: "max-h-[5.75rem] sm:max-h-[6.5rem]" },
];

export default function PartnersSection() {
  const { t } = useLanguage();
  return (
    <section className="border-y-2 border-brand-900 bg-white px-5 py-14 sm:px-10">
      <div className="mx-auto max-w-7xl">
        <Reveal>
          <SectionHeading top={t("Our", "ہمارے", "Hamare")} accent={t("partners", "شراکت دار", "shuraka")} />
        </Reveal>
        <div className="mt-10 grid w-full grid-cols-5 items-center gap-6 sm:gap-10 lg:gap-14">
          {logos.map((logo, index) => (
            <div
              key={logo.name}
              className="logo-reveal flex h-[7rem] items-center justify-center px-1 opacity-0 sm:h-[8rem]"
              style={{ animationDelay: `${index * 0.35}s` }}
            >
              <Image src={logo.src} alt={`${logo.name} logo`} className={`h-auto w-full max-w-full object-contain ${warmTone} ${logo.size}`} />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
