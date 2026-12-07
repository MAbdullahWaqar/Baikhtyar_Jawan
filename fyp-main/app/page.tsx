"use client";

import Link from "next/link";
import HeroDemo from "@/app/components/HeroDemo";
import Image from "next/image";
import { useState } from "react";
import {
  ArrowRight,
  BarChart3,
  Brain,
  CheckCircle2,
  ClipboardCheck,
  Gauge,
  Languages,
  Library,
  MessageCircle,
  Minus,
  Plus,
  ShieldCheck,
  Sparkles,
  TrendingUp,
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
import sparkyIcon from "./images/chatbot.png";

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

  const highlights = [
    {
      icon: Gauge,
      title: t("Adapts to your level", "آپ کی سطح کے مطابق"),
      body: t("From Beginner to Advanced, automatically", "ابتدائی سے اعلیٰ تک، خود بخود"),
    },
    {
      icon: Languages,
      title: t("In your language", "آپ کی زبان میں"),
      body: t("English, Urdu or Roman Urdu", "انگریزی، اردو یا رومن اردو"),
    },
    {
      icon: Library,
      title: t("Videos, articles & PDFs", "ویڈیوز، مضامین اور PDF"),
      body: t("Picked for every question", "ہر سوال کے لیے منتخب"),
    },
    {
      icon: ShieldCheck,
      title: t("Safety first", "حفاظت پہلے"),
      body: t("Precautions before any hands-on step", "ہر عملی قدم سے پہلے احتیاطیں"),
    },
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

  const sparkyPoints = [
    t("Knows your level and the weak spots from your last quiz", "آپ کی سطح اور پچھلے کوئز کی کمزوریاں جانتا ہے"),
    t("Answers from the NAVTTC, TEVTA and BTEC curriculum material", "NAVTTC، TEVTA اور BTEC نصابی مواد سے جواب دیتا ہے"),
    t("Adds a video, article and PDF when they would help", "جب مفید ہو تو ویڈیو، مضمون اور PDF بھی دیتا ہے"),
    t("Saves your chats day by day, and can read answers aloud", "آپ کی چیٹس دن بہ دن محفوظ کرتا ہے اور جوابات سنا بھی سکتا ہے"),
  ];

  const resourceBenefits = [
    {
      icon: Gauge,
      title: t("Matched to your level", "آپ کی سطح کے مطابق"),
      body: t("A beginner gets introductions, an advanced learner gets testing and troubleshooting.", "ابتدائی سیکھنے والے کو تعارف ملتا ہے، اعلیٰ سطح والے کو ٹیسٹنگ اور خرابی کی تشخیص۔"),
    },
    {
      icon: CheckCircle2,
      title: t("Checked before you see them", "دکھانے سے پہلے جانچے ہوئے"),
      body: t("Every link is opened first, so you never land on a dead page.", "ہر لنک پہلے کھول کر دیکھا جاتا ہے، اس لیے آپ کبھی خراب صفحے پر نہیں پہنچتے۔"),
    },
    {
      icon: ShieldCheck,
      title: t("No shops or advertisements", "نہ دکانیں، نہ اشتہار"),
      body: t("Shops, CVs and social media posts are filtered out.", "دکانیں، سی وی اور سوشل میڈیا پوسٹس ہٹا دی جاتی ہیں۔"),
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

  return (
    <div className={`min-h-screen bg-[#fbf8f2] text-stone-900 ${urdu ? "urdu-text" : ""}`}>
      <LandingNavbar />

      {/* ───────── Hero ───────── */}
      <section className="hero-glow relative overflow-hidden text-white">
        <svg className="pointer-events-none absolute inset-0 h-full w-full opacity-60" viewBox="0 0 1200 700" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
          <g fill="none" stroke="rgba(167,243,208,0.14)" strokeWidth="1.5">
            <path d="M0 120H220l40 40h180l30-30h220" />
            <path d="M0 330H140l50-50h260l40 40h300" />
            <path d="M0 560H300l60-60h220l40 40h380" />
            <path d="M700 0v120l50 50v180l-40 40v120" />
            <path d="M980 0v200l-60 60v220l60 60v160" />
          </g>
          <g fill="none" stroke="#fbbf24" strokeWidth="2.5" strokeLinecap="round">
            <path className="trace-run" d="M0 120H220l40 40h180l30-30h220" />
            <path className="trace-run slow" d="M0 330H140l50-50h260l40 40h300" />
            <path className="trace-run" style={{ animationDelay: "-2s" }} d="M700 0v120l50 50v180l-40 40v120" />
            <path className="trace-run slow" d="M980 0v200l-60 60v220l60 60v160" />
          </g>
          <g fill="#fbbf24" fillOpacity="0.55">
            <circle cx="440" cy="160" r="3.5" />
            <circle cx="750" cy="170" r="3.5" />
            <circle cx="920" cy="260" r="3.5" />
            <circle cx="360" cy="500" r="3.5" />
          </g>
        </svg>

        <div className="relative mx-auto grid max-w-7xl items-center gap-14 px-5 py-16 sm:px-8 lg:grid-cols-12 lg:py-24">
          <div className="min-w-0 lg:col-span-6">
            <p className="rise-in inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-emerald-50 backdrop-blur">
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-spark-400 opacity-70" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-spark-400" />
              </span>
              {t("Built on NAVTTC & TEVTA curricula", "NAVTTC اور TEVTA نصاب پر مبنی")}
            </p>
            <h1 className="rise-in rise-in-1 mt-6 text-4xl font-extrabold leading-[1.05] tracking-tight sm:text-5xl lg:text-[3.6rem]">
              {t("Learn the trade.", "کام سیکھیں۔")}
              <br />
              <span className="bg-gradient-to-r from-spark-300 via-spark-400 to-spark-500 bg-clip-text text-transparent">
                {t("Your way, your language.", "اپنے انداز، اپنی زبان میں۔")}
              </span>
            </h1>
            <p className="rise-in rise-in-2 mt-6 max-w-xl text-lg leading-relaxed text-emerald-50/80">
              {t(
                "A tutor that remembers your level and mistakes, explains in English, Urdu or Roman Urdu, and hands you the right video, article and PDF with every answer.",
                "ایک ٹیوٹر جو آپ کی سطح اور غلطیاں یاد رکھتا ہے، انگریزی، اردو یا رومن اردو میں سمجھاتا ہے، اور ہر جواب کے ساتھ صحیح ویڈیو، مضمون اور PDF دیتا ہے۔"
              )}
            </p>
            {!isLoading && (
              <div className="rise-in rise-in-3 mt-9 flex flex-wrap items-center gap-3">
                <Link
                  href={primaryCta}
                  className="group inline-flex items-center gap-2 rounded-xl bg-spark-400 px-7 py-3.5 text-sm font-bold text-stone-900 shadow-lg shadow-spark-500/30 transition hover:bg-spark-300"
                >
                  {isLoggedIn ? t("Go to my dashboard", "میرے ڈیش بورڈ پر جائیں") : t("Start learning free", "مفت سیکھنا شروع کریں")}
                  <ArrowRight className={arrow} />
                </Link>
                <Link
                  href="/tutor"
                  className="group inline-flex items-center gap-2 rounded-xl border border-white/25 bg-white/5 px-7 py-3.5 text-sm font-semibold text-white backdrop-blur transition hover:bg-white/15"
                >
                  <Sparkles className="h-4 w-4 text-spark-400" />
                  {t("Try guided learning", "رہنمائی شدہ سیکھنا آزمائیں")}
                </Link>
              </div>
            )}
            <ul className="rise-in rise-in-3 mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-emerald-100/70">
              <li className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-spark-400" />{t("3 languages", "3 زبانیں")}</li>
              <li className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-spark-400" />{t("Adapts after every quiz", "ہر کوئز کے بعد ڈھلتا ہے")}</li>
              <li className="inline-flex items-center gap-2"><span className="h-1.5 w-1.5 rounded-full bg-spark-400" />{t("Self-paced", "اپنی رفتار سے")}</li>
            </ul>
          </div>

          <div className="rise-in rise-in-2 min-w-0 lg:col-span-6">
            <HeroDemo />
          </div>
        </div>
      </section>

      {/* ───────── Highlights ───────── */}
      <section className="border-b border-stone-200 bg-[#fbf8f2]">
        <div className="mx-auto max-w-7xl px-5 py-10 sm:px-8">
          <div className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-stone-200 bg-stone-200 shadow-sm lg:grid-cols-4">
            {highlights.map((h) => (
              <div key={h.title} className="bg-white px-5 py-5 sm:px-6">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand-50">
                  <h.icon className="h-5 w-5 text-brand-600" />
                </span>
                <p className="mt-3 text-sm font-semibold text-stone-900">{h.title}</p>
                <p className="mt-0.5 text-xs leading-snug text-stone-500 sm:text-sm">{h.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ───────── Partners (logos unchanged) ───────── */}
      <section className="border-b border-stone-200 bg-white">
        <div className="mx-auto max-w-7xl px-5 py-12 sm:px-8">
          <p className="text-center text-xs font-semibold uppercase tracking-[0.14em] text-stone-400">
            {t("In collaboration with", "اشتراک کے ساتھ")}
          </p>
          <div className="mt-6 grid w-full grid-cols-5 items-center gap-6 sm:gap-10 lg:gap-14">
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

      {/* ───────── Features ───────── */}
      <section id="features" className="scroll-mt-24 bg-white">
        <div className="mx-auto max-w-7xl px-5 py-20 sm:px-8">
          <div className="max-w-2xl">
            <span className="section-eyebrow">{t("Platform", "پلیٹ فارم")}</span>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-brand-900 sm:text-4xl">
              {t("What the system gives each learner", "نظام ہر سیکھنے والے کو کیا دیتا ہے")}
            </h2>
          </div>
          <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {features.map((f) => (
              <article key={f.title} className="card-surface p-6">
                <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                  <f.icon className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-base font-semibold text-stone-900">{f.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-stone-600">{f.body}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      {/* ───────── Meet Sparky ───────── */}
      <section className="border-y border-stone-200 bg-stone-50/60">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 py-20 sm:px-8 lg:grid-cols-12">
          <div className="flex justify-center lg:col-span-4">
            <div className="relative flex h-56 w-56 items-center justify-center rounded-[2rem] bg-gradient-to-br from-brand-800 to-brand-900 shadow-2xl shadow-brand-900/20 sm:h-64 sm:w-64">
              <div className="grid-backdrop absolute inset-0 rounded-[2rem] opacity-30" aria-hidden="true" />
              <Image src={sparkyIcon} alt="Sparky" className="relative h-36 w-36 object-contain sm:h-44 sm:w-44" />
            </div>
          </div>
          <div className="lg:col-span-8">
            <span className="section-eyebrow">{t("Meet Sparky", "اسپارکی سے ملیے")}</span>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-brand-900 sm:text-4xl">
              {t("Your personal AI tutor, not a generic chatbot", "آپ کا ذاتی اے آئی ٹیوٹر، عام چیٹ بوٹ نہیں")}
            </h2>
            <p className="mt-4 max-w-2xl text-stone-600">
              {t(
                "Sparky is the tutor you chat with inside Teachus. Because it sits on top of your learner profile, it answers at your level and builds on what you have already struggled with.",
                "اسپارکی وہ ٹیوٹر ہے جس سے آپ Teachus کے اندر بات کرتے ہیں۔ چونکہ یہ آپ کی لرنر پروفائل کے اوپر کام کرتا ہے، اس لیے آپ کی سطح کے مطابق جواب دیتا ہے اور اس پر بنتا ہے جس میں آپ پہلے مشکل محسوس کر چکے ہیں۔"
              )}
            </p>
            <ul className="mt-6 grid gap-3 sm:grid-cols-2">
              {sparkyPoints.map((line) => (
                <li key={line} className="flex items-start gap-2.5 text-sm text-stone-700">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" />
                  {line}
                </li>
              ))}
            </ul>
            <Link
              href="/tutor?view=chat"
              className="group mt-8 inline-flex items-center gap-2 rounded-xl bg-brand-800 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-brand-900/20 transition hover:bg-brand-700"
            >
              {t("Chat with Sparky", "اسپارکی سے بات کریں")}
              <ArrowRight className={arrow} />
            </Link>
          </div>
        </div>
      </section>

      {/* ───────── Resource agent ───────── */}
      <section className="bg-brand-900 text-white">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-5 py-20 sm:px-8 lg:grid-cols-2">
          <div>
            <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.12em] text-spark-400">
              <span className="h-0.5 w-6 rounded bg-spark-500" />
              {t("Go deeper", "مزید گہرائی میں")}
            </span>
            <h2 className="mt-3 text-3xl font-bold tracking-tight sm:text-4xl">
              {t("The right video, article and PDF for every question", "ہر سوال کے لیے درست ویڈیو، مضمون اور PDF")}
            </h2>
            <p className="mt-4 text-stone-300">
              {t(
                "Ask a question and you also get one video, one article and one PDF to go deeper, taken from reviewed curriculum material first and the wider web only when needed.",
                "سوال پوچھیں تو گہرائی میں جانے کے لیے ایک ویڈیو، ایک مضمون اور ایک PDF بھی ملتا ہے، جو پہلے جانچے ہوئے نصابی مواد سے اور ضرورت پڑنے پر ہی وسیع ویب سے لیا جاتا ہے۔"
              )}
            </p>
            <ul className="mt-6 space-y-3 text-sm text-stone-200">
              {[
                t("One video, one article and one PDF per question", "ہر سوال کے لیے ایک ویڈیو، ایک مضمون اور ایک PDF"),
                t("Open them from Sparky chat or Guided Learning", "انہیں اسپارکی چیٹ یا رہنمائی شدہ سیکھنا سے کھولیں"),
              ].map((line) => (
                <li key={line} className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-spark-400" />
                  {line}
                </li>
              ))}
            </ul>
          </div>
          <div className="grid gap-3">
            {resourceBenefits.map((b) => (
              <div key={b.title} className="flex items-start gap-4 rounded-xl border border-white/10 bg-white/5 px-5 py-4 backdrop-blur">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-spark-500 text-brand-900">
                  <b.icon className="h-5 w-5" />
                </span>
                <div>
                  <p className="text-sm font-semibold">{b.title}</p>
                  <p className="mt-1 text-sm leading-relaxed text-stone-300">{b.body}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ───────── FAQ ───────── */}
      <section className="border-t border-stone-200 bg-stone-50/60">
        <div className="mx-auto max-w-3xl px-5 py-20 sm:px-8">
          <div className="text-center">
            <span className="section-eyebrow">{t("FAQ", "سوالات")}</span>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-brand-900 sm:text-4xl">
              {t("Frequently asked questions", "اکثر پوچھے گئے سوالات")}
            </h2>
          </div>
          <div className="mt-10 space-y-3">
            {faqs.map((faq, index) => {
              const open = openFaq === index;
              return (
                <div key={faq.q} className="overflow-hidden rounded-xl border border-stone-200 bg-white">
                  <button
                    type="button"
                    onClick={() => setOpenFaq(open ? null : index)}
                    aria-expanded={open}
                    className="flex w-full items-center justify-between gap-4 px-5 py-4 text-start"
                  >
                    <h3 className="text-sm font-semibold text-stone-900 sm:text-base">{faq.q}</h3>
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-700">
                      {open ? <Minus className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
                    </span>
                  </button>
                  <div className={`grid transition-all duration-300 ease-in-out ${open ? "grid-rows-[1fr]" : "grid-rows-[0fr]"}`}>
                    <div className="overflow-hidden">
                      <p className="px-5 pb-5 text-sm leading-relaxed text-stone-600">{faq.a}</p>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ───────── Final call to action ───────── */}
      <section className="bg-gradient-to-br from-brand-800 to-brand-900 text-white">
        <div className="mx-auto max-w-4xl px-5 py-16 text-center sm:px-8">
          <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
            {t("Learn with a system that adapts to you", "ایسے سسٹم کے ساتھ سیکھیں جو آپ کے مطابق ڈھلتا ہے")}
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-stone-300">
            {t("Create your profile, take your first quiz, and watch your lessons change.", "اپنی پروفائل بنائیں، پہلا کوئز دیں، اور دیکھیں کہ آپ کے اسباق کیسے بدلتے ہیں۔")}
          </p>
          {!isLoading && (
            <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
              <Link
                href={primaryCta}
                className="group inline-flex items-center gap-2 rounded-xl bg-spark-500 px-7 py-3 text-sm font-semibold text-brand-900 shadow-lg transition hover:bg-spark-400"
              >
                {isLoggedIn ? t("Go to my dashboard", "میرے ڈیش بورڈ پر جائیں") : t("Create your profile", "اپنی پروفائل بنائیں")}
                <ArrowRight className={arrow} />
              </Link>
              <Link
                href="/#how-it-works"
                className="rounded-xl border border-white/25 px-7 py-3 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                {t("See how it works", "دیکھیں یہ کیسے کام کرتا ہے")}
              </Link>
            </div>
          )}
        </div>
      </section>

      <SiteFooter urdu={urdu} />
    </div>
  );
}
