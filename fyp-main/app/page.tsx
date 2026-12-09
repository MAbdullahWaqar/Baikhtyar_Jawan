"use client";

import Link from "next/link";
import HeroDemo from "@/app/components/HeroDemo";
import HeroEngine from "@/app/components/HeroEngine";
import Preloader from "@/app/components/Preloader";
import { Drift, Reveal } from "@/app/components/motion";
import Image from "next/image";
import { useState } from "react";
import {
  ArrowRight,
  BarChart3,
  Brain,
  ClipboardCheck,
  FileText,
  Gauge,
  Languages,
  Library,
  MessageCircle,
  Minus,
  Plus,
  PlayCircle,
  Volume2,
  Wand2,
} from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { isUrdu } from "@/lib/uiLanguage";
import { LandingNavbar } from "@/app/components/LandingNavbar";
import { SiteFooter } from "@/app/components/SiteFooter";
import logoTevta from "./images/tevta.png";
import logoNavttc from "./images/navttc.png";
import logoDaad from "./images/daad.png";
import logoDfki from "./images/dfki.png";
import logoMachvis from "./images/machvis.png";

export default function Home() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);
  const { user, isLoggedIn, isLoading } = useAuth();
  const urdu = isUrdu((user as { preferredLanguage?: string } | null)?.preferredLanguage);
  const t = (en: string, ur: string) => (urdu ? ur : en);
  const arrow = `h-4 w-4 transition-transform group-hover:translate-x-0.5 ${urdu ? "rotate-180 group-hover:-translate-x-0.5" : ""}`;

  // Partner logos: same files, sizes and tone treatment as before.
  const partnerLogoWarmTone =
    "[filter:grayscale(100%)_sepia(72%)_saturate(48%)_hue-rotate(343deg)_contrast(1.04)_brightness(1.12)]";
  const partnerLogos = [
    { name: "TEVTA", src: logoTevta, compact: true },
    { name: "NAVTTC", src: logoNavttc },
    { name: "DAAD", src: logoDaad, compact: true },
    { name: "DFKI", src: logoDfki, large: true },
    { name: "MachVIS", src: logoMachvis },
  ];

  const features = [
    {
      icon: Gauge,
      title: t("Adaptive level and score", "خود بخود بدلنے والی سطح اور اسکور"),
      body: t(
        "Your progress, and a Beginner, Intermediate or Advanced level that follow your real quiz results.",
        "پرسنلائزیشن اسکور اور ابتدائی، درمیانی یا اعلیٰ سطح جو آپ کے اصل کوئز نتائج کے ساتھ بدلتی ہے۔"
      ),
    },
    {
      icon: Wand2,
      title: t("Personalized lessons", "ذاتی نوعیت کے اسباق"),
      body: t(
        "Lessons rewritten for your level, with your previous quiz feedback built in.",
        "آپ کی سطح کے مطابق دوبارہ لکھے گئے اسباق، جن میں آپ کے پچھلے کوئز کا فیڈبیک شامل ہوتا ہے۔"
      ),
    },
    {
      icon: MessageCircle,
      title: t("Sparky, your AI tutor", "اسپارکی، آپ کا اے آئی ٹیوٹر"),
      body: t(
        "Ask anything and get an answer grounded in the curriculum, pitched at your level, with safety precautions first for hands-on checks.",
        "کچھ بھی پوچھیں اور نصاب پر مبنی، آپ کی سطح کے مطابق جواب پائیں، اور عملی جانچ سے پہلے حفاظتی احتیاطیں۔"
      ),
    },
    {
      icon: Brain,
      title: t("Learner memory", "سیکھنے والے کی یادداشت"),
      body: t(
        "The system remembers your profile and preferences, so each answer fits how you learn.",
        "نظام آپ کی پروفائل اور ترجیحات یاد رکھتا ہے تاکہ ہر جواب آپ کے سیکھنے کے انداز کے مطابق ہو۔"
      ),
    },
    {
      icon: ClipboardCheck,
      title: t("AI-judged quizzes and assessment", "اے آئی سے جانچے گئے کوئز اور اسیسمنٹ"),
      body: t(
        "Written answers, scored with feedback. The automated assessment draws questions to match your level.",
        "تحریری جوابات، نمبروں اور فیڈبیک کے ساتھ۔ خودکار اسیسمنٹ آپ کی سطح کے مطابق سوالات چنتا ہے۔"
      ),
    },
    {
      icon: Library,
      title: t("Curated learning resources", "منتخب تعلیمی وسائل"),
      body: t(
        "One video, one article and one PDF for your question, matched to your level and checked to be live before you see them.",
        "آپ کے سوال کے لیے ایک ویڈیو، ایک مضمون اور ایک PDF، آپ کی سطح کے مطابق اور دکھانے سے پہلے جانچے ہوئے۔"
      ),
    },
    {
      icon: Languages,
      title: t("Learn in your language", "اپنی زبان میں سیکھیں"),
      body: t(
        "Write in English, Urdu or Roman Urdu. Replies come back in the language saved in your profile.",
        "انگریزی، اردو یا رومن اردو میں لکھیں۔ جوابات آپ کی پروفائل میں محفوظ زبان میں آتے ہیں۔"
      ),
    },
    {
      icon: BarChart3,
      title: t("Progress dashboard", "پیش رفت ڈیش بورڈ"),
      body: t(
        "Your level, average quiz score, progress and studied topics in one place.",
        "آپ کی سطح، اوسط کوئز اسکور، پرسنلائزیشن اسکور اور پڑھے گئے موضوعات ایک جگہ۔"
      ),
    },
    {
      icon: Volume2,
      title: t("Listen aloud", "سن کر سیکھیں"),
      body: t(
        "Lessons and tutor answers can be read out loud in English or Urdu.",
        "اسباق اور ٹیوٹر کے جوابات انگریزی یا اردو میں سنے جا سکتے ہیں۔"
      ),
    },
  ];

  const faqs = [
    {
      q: t("How does the system know my level?", "نظام کو میری سطح کیسے معلوم ہوتی ہے؟"),
      a: t(
        "From your quiz results. Each quiz nudges your progress, which decides whether you study at Beginner, Intermediate or Advanced level.",
        "آپ کے کوئز نتائج سے۔ ہر کوئز آپ کے پرسنلائزیشن اسکور کو تھوڑا بدلتا ہے، اور اسکور ابتدائی، درمیانی یا اعلیٰ سطح میں بدل جاتا ہے۔"
      ),
    },
    {
      q: t("Will one bad quiz lower my level?", "کیا ایک برا کوئز میری سطح گھٹا دے گا؟"),
      a: t(
        "No. Your level only changes when 2 of your last 3 quizzes point to the same new level, and no single quiz can move your score by more than 5 points.",
        "نہیں۔ آپ کی سطح تب بدلتی ہے جب آخری 3 میں سے 2 کوئز ایک ہی نئی سطح بتائیں، اور کوئی ایک کوئز آپ کا اسکور 5 پوائنٹ سے زیادہ نہیں بدل سکتا۔"
      ),
    },
    {
      q: t("Which languages can I use?", "میں کون سی زبانیں استعمال کر سکتا ہوں؟"),
      a: t(
        "English, Urdu and Roman Urdu. Choose one at registration and change it any time from your dashboard.",
        "انگریزی، اردو اور رومن اردو۔ رجسٹریشن پر ایک چنیں اور کسی بھی وقت ڈیش بورڈ سے تبدیل کریں۔"
      ),
    },
    {
      q: t("Do I need prior technical knowledge?", "کیا پہلے سے تکنیکی علم ضروری ہے؟"),
      a: t(
        "No. You start at the Beginner level and the system moves you up as your results show you are ready.",
        "نہیں۔ آپ ابتدائی سطح سے شروع کرتے ہیں اور جیسے ہی نتائج بتاتے ہیں کہ آپ تیار ہیں، نظام آپ کو آگے لے جاتا ہے۔"
      ),
    },
    {
      q: t("Is the learning self-paced?", "کیا سیکھنا اپنی رفتار کے مطابق ہے؟"),
      a: t("Yes, you can learn any time at your own pace.", "جی ہاں، آپ کسی بھی وقت اپنی رفتار کے مطابق سیکھ سکتے ہیں۔"),
    },
    {
      q: t("Where do the recommended videos, articles and PDFs come from?", "تجویز کردہ ویڈیوز، مضامین اور PDF کہاں سے آتے ہیں؟"),
      a: t(
        "From our reviewed curriculum catalogue first, then from the web when a topic is not covered. Shops, CVs and social media are filtered out and every link is opened and checked before it is shown.",
        "پہلے ہمارے جانچے ہوئے نصابی کیٹلاگ سے، اور اگر موضوع شامل نہ ہو تو ویب سے۔ دکانیں، سی وی اور سوشل میڈیا ہٹا دیے جاتے ہیں اور ہر لنک دکھانے سے پہلے کھول کر جانچا جاتا ہے۔"
      ),
    },
  ];

  const primaryCta = isLoggedIn ? "/dashboard" : "/register";

  const marqueeTop = t("Your level · Your language · Your pace · ", "آپ کی سطح · آپ کی زبان · آپ کی رفتار · ");
  const marqueeBottom = t("Ask · Learn · Fix the fault · Ask · ", "پوچھیں · سیکھیں · خرابی ٹھیک کریں · ");

  const photo = (src: string, caption: string, extra: string) => (
    <figure className={extra}>
      <figcaption className="mb-1.5 text-[10px] font-bold uppercase tracking-[0.18em] text-brand-400">{caption}</figcaption>
      <div className="overflow-hidden rounded-lg">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={src} alt="" className="h-full w-full object-cover transition duration-700 hover:scale-105" />
      </div>
    </figure>
  );

  return (
    <div className={`min-h-screen overflow-x-clip bg-[#f6f1e8] text-brand-900 ${urdu ? "urdu-text" : ""}`}>
      <Preloader />
      <LandingNavbar />

      {/* ───────── Hero: the engine drawing ───────── */}
      <section className="topo relative grid min-h-[calc(100svh-68px)] items-center gap-8 px-4 py-8 sm:px-8 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <h1 className="rise-in text-[12vw] sm:text-6xl xl:text-7xl">
            <span className="display block">{t("See what\u2019s", "دیکھیں")}</span>
            <span className="serif block leading-[0.95] text-spark-600">{t("under the hood", "بونٹ کے نیچے کیا ہے")}</span>
          </h1>
          <p className="rise-in rise-in-1 mt-5 max-w-md text-base leading-relaxed text-brand-700">
            {t(
              "A tutor that remembers your level and mistakes, and explains auto electrics in English, Urdu or Roman Urdu.",
              "ایک ٹیوٹر جو آپ کی سطح اور غلطیاں یاد رکھتا ہے، اور آٹو الیکٹرکس انگریزی، اردو یا رومن اردو میں سمجھاتا ہے۔"
            )}
          </p>
          {!isLoading && (
            <Link href={primaryCta} className="btn-volt rise-in rise-in-2 mt-7">
              {isLoggedIn ? t("My dashboard", "میرا ڈیش بورڈ") : t("Start learning free", "مفت سیکھنا شروع کریں")}
              <ArrowRight className={arrow} />
            </Link>
          )}
          <p className="mt-7 flex items-center gap-2.5 text-[11px] font-extrabold uppercase tracking-[0.16em] text-brand-500">
            <span className="h-2.5 w-2.5 shrink-0 animate-ping rounded-full bg-spark-500" />
            {t("Tap any part of the engine to ask the tutor", "ٹیوٹر سے پوچھنے کے لیے انجن کا کوئی پرزہ دبائیں")}
          </p>
        </div>
        <div className="rise-in rise-in-2 min-w-0 lg:col-span-8">
          <HeroEngine />
        </div>
      </section>

      {/* ───────── Giant moving type + Sparky live ───────── */}
      <section className="topo relative overflow-hidden bg-brand-900 py-24 text-[#f6f1e8]">
        <div className="pointer-events-none absolute inset-0 flex flex-col justify-center gap-4 whitespace-nowrap" aria-hidden="true">
          <Drift x={-700}>
            <p className="serif ps-[10vw] text-[13vw] leading-none text-spark-400">{marqueeTop.repeat(3)}</p>
          </Drift>
          <Drift x={700}>
            <p className="display -ms-[90vw] text-[13vw] text-[#f6f1e8]/90">{marqueeBottom.repeat(3)}</p>
          </Drift>
        </div>
        <Reveal className="relative mx-auto max-w-xl px-5">
          <p className="mb-4 text-center text-[11px] font-extrabold uppercase tracking-[0.25em] text-spark-400">
            {t("A message to Sparky", "اسپارکی کو پیغام")}
          </p>
          <HeroDemo />
        </Reveal>
      </section>

      {/* ───────── Floating story ───────── */}
      <section className="topo relative overflow-hidden px-5 py-28 sm:px-10">
        <div className="mx-auto grid max-w-6xl gap-x-10 gap-y-16 md:grid-cols-12">
          <Drift y={-90} className="md:col-span-3">
            {photo("/images/image2.png", t("Lighting circuits", "لائٹنگ سرکٹ"), "")}
          </Drift>
          <div className="md:col-span-5 md:col-start-5">
            <Reveal>
              <p className="serif text-center text-3xl leading-tight sm:text-5xl">
                {t("It doesn\u2019t matter ", "یہ اہم نہیں کہ آپ ")}
                <span className="display">{t("where", "کہاں")}</span>
                {t(" you start. It\u2019s ", " سے شروع کرتے ہیں۔ اہم یہ ہے کہ ")}
                <span className="display">{t("how", "کیسے")}</span>
                {t(" you progress.", " آگے بڑھتے ہیں۔")}
              </p>
            </Reveal>
          </div>
          <Drift y={120} className="hidden md:col-span-2 md:col-start-11 md:block">
            {photo("/images/image3.png", t("Dashboard & instruments", "ڈیش بورڈ اور آلات"), "grayscale")}
          </Drift>

          <Drift y={70} className="md:col-span-3 md:col-start-2">
            <div className="rounded-xl bg-brand-900 p-5 text-[#f6f1e8] shadow-2xl">
              <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-brand-300">{t("Example level", "مثالی سطح")}</p>
              <p className="display mt-3 text-3xl text-spark-400">{t("Intermediate", "درمیانی")}</p>
              <div className="mt-4 h-2 rounded-full bg-white/10">
                <div className="h-full w-[52%] rounded-full bg-spark-400" />
              </div>
              <p className="mt-3 text-sm text-brand-200">{t("Changes only when 2 of your last 3 quizzes agree.", "صرف تب بدلتی ہے جب آخری 3 میں سے 2 کوئز متفق ہوں۔")}</p>
            </div>
          </Drift>
          <Drift y={-60} className="md:col-span-5 md:col-start-6">
            {photo("/images/image4.png", t("Safety systems", "حفاظتی نظام"), "")}
          </Drift>

          <Drift y={-110} className="md:col-span-4">
            {photo("/images/image1.png", t("Hands-on trade", "عملی کام"), "")}
          </Drift>
          <div className="md:col-span-4 md:col-start-6">
            <Reveal>
              <p className="serif text-2xl leading-snug sm:text-3xl">
                {t(
                  "Every question gets one video, one article and one PDF, opened and checked before you see them.",
                  "ہر سوال کے ساتھ ایک ویڈیو، ایک مضمون اور ایک PDF، دکھانے سے پہلے کھول کر جانچے ہوئے۔"
                )}
              </p>
            </Reveal>
          </div>
          <Drift y={100} className="md:col-span-3 md:col-start-10">
            <div className="space-y-3">
              {[
                { icon: PlayCircle, label: t("Video", "ویڈیو") },
                { icon: FileText, label: t("Article", "مضمون") },
                { icon: Library, label: "PDF" },
              ].map((r, i) => (
                <div key={r.label} className="flex items-center gap-3 rounded-xl border-2 border-brand-900 bg-white p-4" style={{ marginInlineStart: i * 18 }}>
                  <r.icon className="h-6 w-6" />
                  <span className="display text-xl">{r.label}</span>
                </div>
              ))}
            </div>
          </Drift>
        </div>
      </section>

      {/* ───────── Toolkit ───────── */}
      <section id="features" className="scroll-mt-20 bg-[#12100e] px-4 py-24 text-[#f6f1e8] sm:px-8">
        <Reveal>
          <h2 className="text-5xl sm:text-7xl lg:text-8xl">
            <span className="display block">{t("The toolkit", "ٹول کٹ")}</span>
            <span className="serif block text-spark-400">{t("built around you", "آپ کے لیے بنی")}</span>
          </h2>
        </Reveal>
        <div className="mt-14 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f, i) => (
            <Reveal key={f.title} as="article" delay={(i % 3) * 90} className="h-full">
              <div className="notch group flex h-full min-h-[17rem] flex-col justify-between rounded-xl border border-white/10 bg-white/[0.03] p-6 transition-colors duration-300 hover:bg-spark-400 hover:text-brand-900">
                <div className="flex items-start justify-between">
                  <f.icon className="h-12 w-12 text-spark-400 transition duration-500 group-hover:rotate-[-10deg] group-hover:scale-110 group-hover:text-brand-900" strokeWidth={1.4} />
                  <span className="serif text-2xl text-white/25 group-hover:text-brand-900/50">{String(i + 1).padStart(2, "0")}</span>
                </div>
                <div>
                  <h3 className="display text-2xl leading-none">{f.title}</h3>
                  <p className="mt-3 text-sm leading-relaxed opacity-75">{f.body}</p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
        <div className="mt-12 flex justify-center">
          <Link href="/tutor" className="btn-volt">
            {t("Open the tutor", "ٹیوٹر کھولیں")}
            <ArrowRight className={arrow} />
          </Link>
        </div>
      </section>

      {/* ───────── Partners (logos unchanged) ───────── */}
      <section className="relative overflow-hidden px-5 py-24 sm:px-10">
        <Drift x={-240} className="pointer-events-none absolute inset-x-0 top-6">
          <p className="serif text-center text-[18vw] italic leading-none text-spark-400/70" style={{ textTransform: "none" }} aria-hidden="true">
            {t("together", "ساتھ")}
          </p>
        </Drift>
        <div className="relative mx-auto max-w-7xl">
          <h2 className="text-4xl sm:text-6xl">
            <span className="display block">{t("Partners", "شراکت دار")}</span>
            <span className="serif block">{t("& collaborators", "اور معاونین")}</span>
          </h2>
          <div className="mt-16 grid w-full grid-cols-5 items-center gap-6 sm:gap-10 lg:gap-14">
            {partnerLogos.map((partner, index) => (
              <div
                key={partner.name}
                className="animate-logo-reveal flex h-[7rem] items-center justify-center px-1 opacity-0 sm:h-[8rem]"
                style={{ animationDelay: `${index * 0.35}s` }}
              >
                <Image
                  src={partner.src}
                  alt={`${partner.name} logo`}
                  className={`h-auto w-full max-w-full object-contain ${partnerLogoWarmTone} ${
                    partner.compact
                      ? "max-h-[4.25rem] sm:max-h-[5rem]"
                      : partner.large
                        ? "max-h-[7.5rem] sm:max-h-[8.5rem]"
                        : "max-h-[5.75rem] sm:max-h-[6.5rem]"
                  }`}
                />
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ───────── FAQ ───────── */}
      <section className="px-5 pb-12 pt-8 sm:px-10">
        <div className="mx-auto max-w-4xl">
          <Reveal>
            <h2 className="display text-center text-4xl sm:text-6xl">
              {t("Good", "اچھے")} <span className="serif">{t("questions", "سوالات")}</span>
            </h2>
          </Reveal>
          <div className="mt-12 border-t-2 border-brand-900">
            {faqs.map((faq, index) => {
              const open = openFaq === index;
              return (
                <div key={faq.q} className="border-b-2 border-brand-900">
                  <button
                    type="button"
                    onClick={() => setOpenFaq(open ? null : index)}
                    aria-expanded={open}
                    className="flex w-full items-center justify-between gap-4 py-5 text-start"
                  >
                    <h3 className="text-lg font-extrabold uppercase tracking-tight sm:text-2xl">{faq.q}</h3>
                    <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg transition-colors ${open ? "bg-spark-400" : "bg-brand-100"}`}>
                      {open ? <Minus className="h-5 w-5" /> : <Plus className="h-5 w-5" />}
                    </span>
                  </button>
                  <div className={`grid transition-all duration-300 ease-in-out ${open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
                    <div className="overflow-hidden">
                      <p className="max-w-2xl pb-6 text-base leading-relaxed text-brand-600">{faq.a}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      <SiteFooter urdu={urdu} />
    </div>
  );
}
