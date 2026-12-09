"use client";

import { BRAND_HEADER as HEADER_BROWN } from "@/lib/theme";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { isUrdu, normalizeLanguage, type UILanguage } from "@/lib/uiLanguage";
import { useLanguage } from "@/hooks/useLanguage";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { ChevronDown, ChevronRight, Loader2 } from "lucide-react";
import { learnerFetch } from "@/lib/backendUrl";
import { TranslationRetry } from "@/components/TranslationRetry";
import type { JudgeResult } from "@/components/QuizFeedbackRetry";

/** Matches curriculum / Sparky brown header */

type AQ = {
  question: string;
  modelAnswer: string;
  difficulty: string;
  knowledgeDimension: string;
  sourceUrl: string;
};

/** Marks "no backend message": shown translated at render time. */
const GENERIC_ERROR = "__generic__";

export default function AssessmentPage() {
  const router = useRouter();
  const { user, isLoggedIn, isLoading } = useAuth();
  const { urdu, t } = useLanguage();
  const sessionToken = user?.sessionToken;
  const enrolled =
    ((user as { course?: string; courseEnrolled?: string } | null)?.course ??
      (user as { courseEnrolled?: string } | null)?.courseEnrolled ??
      "") || "";

  const [questions, setQuestions] = useState<AQ[]>([]);
  const [answers, setAnswers] = useState<string[]>([]);
  const [reviewOpen, setReviewOpen] = useState<boolean[]>([]);
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [grading, setGrading] = useState(false);
  const [results, setResults] = useState<JudgeResult[] | null>(null);
  const [feedbackLanguage, setFeedbackLanguage] = useState<UILanguage>("english");
  const [feedbackId, setFeedbackId] = useState<string | null>(null);
  const [translating, setTranslating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isLoading && (!isLoggedIn || !user?.sessionToken)) {
      router.replace("/login?returnTo=/assessment");
    }
  }, [isLoading, isLoggedIn, router, user?.sessionToken]);

  const fetchQuestions = useCallback(async () => {
    if (!sessionToken) return;
    setLoadingQuestions(true);
    setError(null);
    setResults(null);
    setFeedbackId(null);
    try {
      const res = await learnerFetch("/api/assessment/random-questions", { sessionToken }, { method: "POST" });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error((data as { error?: string }).error || GENERIC_ERROR);
      const q = Array.isArray((data as { questions?: AQ[] }).questions) ? (data as { questions: AQ[] }).questions : [];
      setQuestions(q);
      setAnswers(q.map(() => ""));
      setReviewOpen(q.map(() => false));
    } catch (e) {
      setQuestions([]);
      // Browser network errors are in English, so they get the translated fallback instead.
      setError(e instanceof Error && !(e instanceof TypeError) && e.message ? e.message : GENERIC_ERROR);
    } finally {
      setLoadingQuestions(false);
    }
  }, [sessionToken]);

  useEffect(() => {
    if (!isLoggedIn || !user?.sessionToken) return;
    if (
      enrolled === "Course 1" ||
      enrolled === "Course 2" ||
      enrolled === "Course 3"
    ) {
      void fetchQuestions();
    }
  }, [isLoggedIn, user, enrolled, fetchQuestions]);

  const submitJudge = async () => {
    if (!questions.length || grading || translating) return;
    setGrading(true);
    setError(null);
    try {
      const items = questions.map((q, i) => ({
        question: q.question,
        modelAnswer: q.modelAnswer,
        userAnswer: answers[i] ?? "",
        difficulty: q.difficulty,
        knowledgeDimension: q.knowledgeDimension,
      }));
      const res = await learnerFetch("/api/quiz/judge", user, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error((data as { error?: string }).error || "Grading failed.");
      setResults(Array.isArray(data.results) ? data.results : []);
      setFeedbackLanguage(normalizeLanguage(data.replyLanguage));
      setFeedbackId(data.translationPending ? data.feedbackId : null);
    } catch (e) {
      setResults(null);
      setError(e instanceof Error ? e.message : "Submission failed.");
    } finally {
      setGrading(false);
    }
  };

  const retryFeedback = async () => {
    if (!feedbackId || translating) return;
    setTranslating(true);
    try {
      const response = await learnerFetch(`/api/quiz/judge/${encodeURIComponent(feedbackId)}/localize`, user, {
        method: "POST",
      });
      if (!response.ok) return;
      const data = await response.json();
      if (!data.translationPending) {
        setResults(data.results);
        setFeedbackId(null);
      }
    } catch {
      // Keep the score and retry control visible.
    } finally {
      setTranslating(false);
    }
  };

  const totalMarks = results ? results.reduce((s, r) => s + Number(r.marks || 0), 0) : null;
  const maxMarks = questions.length * 10;

  if (isLoading) {
    return (
      <div
        className="min-h-screen flex flex-col page-bg text-stone-800"
      >
        <SiteHeader />
        <div className="flex flex-1 items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin" style={{ color: HEADER_BROWN }} />
        </div>
      </div>
    );
  }

  if (!isLoggedIn || !user?.sessionToken) return null;

  if (!["Course 1", "Course 2", "Course 3"].includes(enrolled)) {
    return (
      <div
        className={`min-h-screen page-bg text-stone-900 ${urdu ? "urdu-text" : ""}`}
      >
        <SiteHeader />
        <main className="mx-auto max-w-lg px-4 py-16 text-center">
          <div className="rounded-2xl border border-[#d9d0c1]/45 bg-white p-8 shadow-sm">
            <h1 className="text-2xl font-bold text-stone-900 md:text-3xl mb-4">{t("Assessment not available yet", "اسیسمنٹ ابھی دستیاب نہیں", "Assessment abhi dastiyab nahin")}</h1>
            <p className="text-base leading-relaxed text-stone-700 mb-8 md:text-lg">
              {t("Automated assessment isn't set up for your account yet. Please check back soon.", "آپ کے اکاؤنٹ کے لیے خودکار اسیسمنٹ ابھی تیار نہیں ہے۔ براہ کرم بعد میں دوبارہ دیکھیں۔", "Aap ke account ke liye khudkar assessment abhi tayyar nahin hai. Baraye meherbani baad mein dobara dekhein.")}
            </p>
            <Link
              href="/dashboard"
              className="inline-block rounded-xl px-6 py-3 text-base font-bold text-white transition hover:opacity-95"
              style={{ backgroundColor: HEADER_BROWN }}
            >
              {t("Go to dashboard", "ڈیش بورڈ پر جائیں", "Dashboard par jaein")}
            </Link>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div
      className={`min-h-screen page-bg text-stone-900 ${urdu ? "urdu-text" : ""}`}
    >
      <SiteHeader />
      <main className="mx-auto w-full max-w-[min(100%,1100px)] px-4 py-8 sm:px-6 md:px-7 lg:px-8">
        <section className="mb-8 overflow-hidden rounded-2xl border border-[#d9d0c1]/45 bg-white shadow-sm">
          <div className="border-b border-[#d9d0c1]/35 px-5 py-4 text-white sm:px-6 sm:py-5" style={{ backgroundColor: HEADER_BROWN }}>
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl lg:text-4xl">{t("Automated assessment", "خودکار اسیسمنٹ", "Khudkar assessment")}</h1>
            <p className="mt-1 text-sm text-white/90 md:text-base">
              {t("Five randomized questions. Submit them for AI feedback, like the topic quizzes.", "پانچ بے ترتیب سوالات — جمع کرانے کے بعد آپ کو اسکور اور جائزہ ملے گا۔", "Paanch be-tarteeb sawalat — jama karane ke baad aap ko score aur jaiza milega.")}
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => void fetchQuestions()}
                disabled={loadingQuestions || grading || translating}
                className="rounded-lg border border-white/35 bg-white/15 px-4 py-2 text-sm font-bold text-white transition hover:bg-white/25 disabled:opacity-50 md:text-base"
              >
                {loadingQuestions ? (t("Loading…", "لوڈ…", "Load ho raha hai…")) : t("New questions", "نئے سوالات", "Naye sawalat")}
              </button>
            </div>
          </div>
        </section>

        {error ? (
          <div className="mb-6 rounded-xl border border-red-200/90 bg-red-50 px-4 py-3 text-base text-red-800">{error === GENERIC_ERROR ? t("Could not load the assessment. Please try again.", "اسیسمنٹ لوڈ نہیں ہو سکی۔ دوبارہ کوشش کریں۔", "Assessment load nahin ho saki. Dobara koshish karein.") : error}</div>
        ) : null}

        {results && totalMarks !== null ? (
          <div className="mb-8 rounded-2xl border border-[#d9d0c1]/40 bg-[#fbf8f2] p-5 shadow-sm sm:p-6">
            <p className="text-xs font-bold uppercase tracking-wide md:text-sm" style={{ color: HEADER_BROWN }}>
              {t("Score", "نتیجہ", "Nateeja")}
            </p>
            <p className="mt-1 text-3xl font-bold text-stone-900 md:text-4xl">
              {totalMarks} / {maxMarks}
            </p>
            {feedbackId && <TranslationRetry language={feedbackLanguage} busy={translating} onRetry={() => void retryFeedback()} />}
          </div>
        ) : null}

        <div className="space-y-6">
          {loadingQuestions && !questions.length ? (
            <div className="flex justify-center py-16">
              <Loader2 className="h-10 w-10 animate-spin" style={{ color: HEADER_BROWN }} />
            </div>
          ) : null}

          {questions.map((q, i) => {
            const open = reviewOpen[i] ?? false;
            const r = results?.[i];
            return (
              <div key={i} className="rounded-2xl border border-[#d9d0c1]/40 bg-white p-5 shadow-sm sm:p-6">
                <div className="mb-3 flex items-start justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#4d453a] md:text-sm">
                    {t("Q", "سوال", "Sawal")}
                    {i + 1} · {q.difficulty}
                  </span>
                  {r ? (
                    <span
                      className="rounded-full px-3 py-0.5 text-xs font-bold text-white md:text-sm"
                      style={{ backgroundColor: HEADER_BROWN }}
                    >
                      {r.marks}/10
                    </span>
                  ) : null}
                </div>
                <p className="mb-3 text-base font-medium leading-relaxed text-stone-900 md:text-lg">{q.question}</p>
                <textarea
                  className="w-full min-h-[100px] rounded-xl border border-[#d9d0c1]/45 bg-[#fbf8f2] px-4 py-3 text-base outline-none transition focus:border-[#25211c] focus:ring-2 focus:ring-[#25211c]/25 md:text-lg"
                  placeholder={t("Your answer…", "اپنا جواب لکھیں…", "Apna jawab likhein…")}
                  value={answers[i] ?? ""}
                  onChange={(e) => {
                    const next = [...answers];
                    next[i] = e.target.value;
                    setAnswers(next);
                  }}
                  disabled={grading}
                />

                <button
                  type="button"
                  className="mt-3 flex items-center gap-1 text-sm font-semibold md:text-base"
                  style={{ color: HEADER_BROWN }}
                  onClick={() =>
                    setReviewOpen((prev) => {
                      const n = [...prev];
                      n[i] = !n[i];
                      return n;
                    })
                  }
                >
                  {open ? <ChevronDown className="h-4 w-4 shrink-0" /> : <ChevronRight className="h-4 w-4 shrink-0" />}
                  {t("Review model answer & resource", "ماڈل جواب اور ویڈیو", "Model jawab aur video dekhein")}
                </button>

                {open ? (
                  <div className="mt-3 rounded-xl border border-[#d9d0c1]/35 bg-[#f7f3ea] p-4 text-base leading-relaxed md:p-5">
                    <p className="mb-2 font-semibold text-stone-900">{t("Model answer", "ماڈل جواب", "Model jawab")}</p>
                    <p className="mb-4 whitespace-pre-wrap text-stone-800">{q.modelAnswer || "—"}</p>
                    {q.sourceUrl ? (
                      <p>
                        <span className="font-semibold text-stone-900">{t("Resource (video)", "وسیلہ (ویڈیو)", "Wasila (video)")}: </span>
                        <a
                          href={q.sourceUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="font-medium underline underline-offset-2 hover:opacity-90"
                          style={{ color: HEADER_BROWN }}
                        >
                          {q.sourceUrl}
                        </a>
                      </p>
                    ) : (
                      <p className="text-stone-500">{t("No source URL for this item.", "کوئی لنک دستیاب نہیں۔", "Koi link dastiyab nahin.")}</p>
                    )}
                  </div>
                ) : null}

                {r?.suggestion ? (
                  <div className="mt-4 rounded-xl border border-[#d9d0c1]/35 bg-[#ece5d8]/60 px-4 py-3 text-base md:px-5 md:py-4">
                    <p className="mb-1 font-semibold text-stone-900">{t("Feedback", "تجاویز", "Tajaweez")}</p>
                    <p dir={isUrdu(feedbackLanguage) ? "rtl" : "ltr"} className="text-stone-800">{r.suggestion}</p>
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>

        {questions.length > 0 ? (
          <div className="mt-10 flex justify-end">
            <button
              type="button"
              onClick={() => void submitJudge()}
              disabled={grading}
              className="inline-flex items-center gap-2 rounded-xl px-8 py-3 text-base font-bold text-white transition hover:opacity-95 disabled:bg-[#d9d0c1] disabled:text-stone-600 md:text-lg"
              style={{ backgroundColor: HEADER_BROWN }}
            >
              {grading ? <Loader2 className="h-5 w-5 animate-spin" /> : null}
              {grading ? (t("Grading…", "چیک ہو رہا ہے…", "Check ho raha hai…")) : t("Submit for grading", "جمع کروائیں", "Jama karwayein")}
            </button>
          </div>
        ) : null}
      </main>
    </div>
  );
}
