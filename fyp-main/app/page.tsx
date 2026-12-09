"use client";

import { useLanguage } from "@/hooks/useLanguage";
import Preloader from "@/components/motion/Preloader";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import HeroSection from "@/components/landing/HeroSection";
import PartnersSection from "@/components/landing/PartnersSection";
import ShowcaseSection from "@/components/landing/ShowcaseSection";
import CoursesSection from "@/components/landing/CoursesSection";
import FeaturesSection from "@/components/landing/FeaturesSection";
import WhySection from "@/components/landing/WhySection";
import TestimonialsSection from "@/components/landing/TestimonialsSection";
import CtaSection from "@/components/landing/CtaSection";
import FaqSection from "@/components/landing/FaqSection";

/** Landing page: composes the section modules, each of which owns its own layout. */
export default function Home() {
  const { urdu } = useLanguage();
  return (
    <div className={`min-h-screen overflow-x-clip bg-[#f6f1e8] text-brand-900 ${urdu ? "urdu-text" : ""}`}>
      <Preloader />
      <SiteHeader />
      <HeroSection />
      <PartnersSection />
      <ShowcaseSection />
      <CoursesSection />
      <FeaturesSection />
      <WhySection />
      <TestimonialsSection />
      <CtaSection />
      <FaqSection />
      <SiteFooter />
    </div>
  );
}
