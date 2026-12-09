"use client";

import { BRAND_HEADER as HEADER_BROWN } from "@/lib/theme";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { X, ChevronRight, BookOpen, CheckCircle2, Loader2 } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { learnerFetch } from "@/lib/backendUrl";
import type { QuizFeedback } from "@/components/QuizFeedbackRetry";


type QuizQuestion = { question: string; answer: string; difficulty: string };

type QuizModalProps = {
  isOpen: boolean;
  onClose: () => void;
  onCompleted?: (submission?: QuizFeedback & { questions: { question: string; answer: string }[]; userAnswers: string[] }) => void;
  subtopicTitle: string;
  course: 1 | 2 | 3;
  userLevel?: string;
  semester?: string;
  urdu?: boolean;
};

export default function QuizModal({
  isOpen,
  onClose,
  onCompleted,
  subtopicTitle,
  course,
  userLevel = "easy",
  semester = "1",
  urdu = false,
}: QuizModalProps) {
  const { user, setUser } = useAuth();
  const [step, setStep] = useState<"prompt" | "quiz" | "submitting" | "done">("prompt");
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [answers, setAnswers] = useState<string[]>([]);
  const [attemptId, setAttemptId] = useState<string>();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) {
      setStep("prompt");
      setQuestions([]);
      setAnswers([]);
      setAttemptId(undefined);
      setError(null);
    }
  }, [isOpen]);

  const startQuiz = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        title: subtopicTitle,
        level: userLevel,
      });
      if (course === 3) params.set("semester", semester);
      const res = await fetch(`/api/course${course}/quiz?${params}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || (urdu ? "کوئز لوڈ نہیں ہو سکا" : "Failed to load quiz"));
      if (!data.questions?.length) throw new Error(urdu ? "اس عنوان کے لیے سوالات دستیاب نہیں ہیں۔" : "No questions available for this topic.");
      setQuestions(data.questions);
      setAnswers(data.questions.map(() => ""));
      setAttemptId(crypto.randomUUID());
      setStep("quiz");
    } catch (e) {
      setError(e instanceof Error ? e.message : (urdu ? "کوئز لوڈ نہیں ہو سکا" : "Failed to load quiz"));
    } finally {
      setLoading(false);
    }
  };

  const submitQuiz = async () => {
    if (!user?.sessionToken) {
      setError(urdu ? "کوئز جمع کرانے کے لیے لاگ اِن ہونا ضروری ہے۔" : "You must be logged in to submit the quiz.");
      return;
    }
    setStep("submitting");
    setError(null);
    try {
      const res = await learnerFetch("/api/quiz/submit", user, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          attemptId,
          subtopicName: subtopicTitle,
          course: `Course ${course}`,
          questions: questions.map((q) => ({
            question: q.question,
            answer: q.answer,
            difficulty: (q as { difficulty?: string }).difficulty ?? "Easy",
            knowledgeDimension: (q as { knowledgeDimension?: string }).knowledgeDimension ?? "Factual",
          })),
          userAnswers: answers,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || (urdu ? "کوئز جمع نہیں ہو سکا" : "Failed to submit"));
      if (user && (typeof data.personalizationScore === "number" || typeof data.level === "string")) {
        setUser({
          ...user,
          ...(typeof data.personalizationScore === "number" ? { personalizationScore: data.personalizationScore } : {}),
          ...(typeof data.level === "string" ? { level: data.level } : {}),
        });
      }
      window.dispatchEvent(new Event("teachus:progress-updated"));
      setStep("done");
      if (onCompleted) {
        onCompleted({
          questions: questions.map((q) => ({ question: q.question, answer: q.answer })),
          userAnswers: answers,
          judgeResults: data.judgeResults ?? undefined,
          replyLanguage: data.replyLanguage,
          translationPending: data.translationPending,
        });
      }
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : (urdu ? "کوئز جمع نہیں ہو سکا" : "Failed to submit quiz"));
      setStep("quiz");
    }
  };

  const updateAnswer = (index: number, value: string) => {
    const next = [...answers];
    next[index] = value;
    setAnswers(next);
  };

  if (!isOpen) return null;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      className="fixed inset-0 z-[200] flex items-center justify-center p-4"
    >
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
        onClick={step === "prompt" || step === "done" ? onClose : undefined}
        aria-hidden="true"
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.9, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        transition={{ type: "spring", damping: 25, stiffness: 300 }}
        className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-3xl border-2 border-[#d9d0c1]/50 bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          onClick={onClose}
          className="absolute top-5 right-5 z-10 rounded-full p-2 text-stone-600 transition hover:bg-[#f7f3ea] sm:top-6 sm:right-6"
          aria-label="Close"
        >
          <X className="h-5 w-5" />
        </button>

        {step === "prompt" && (
          <div className="p-8 md:p-12 text-center">
            <motion.div
              initial={{ scale: 0.8, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ delay: 0.1 }}
              className="mx-auto mb-6 flex h-20 w-20 items-center justify-center rounded-2xl border border-[#d9d0c1]/40 shadow-sm"
              style={{ backgroundColor: HEADER_BROWN }}
            >
              <BookOpen className="h-10 w-10 text-white" />
            </motion.div>
            <h2 className="mb-3 text-2xl font-bold text-stone-900 md:text-3xl">
              {urdu ? "فوری کوئز کے لیے تیار ہیں؟" : "Ready for a Quick Quiz?"}
            </h2>
            <p className="mx-auto mb-8 max-w-md text-base leading-relaxed text-stone-700 md:text-lg">
              {urdu
                ? `اپنی سطح کے مطابق 5 ذاتی سوالات کے ساتھ "${subtopicTitle}" کی سمجھ چیک کریں۔ سکون سے جواب دیں۔`
                : `Test your understanding of "${subtopicTitle}" with 5 personalized questions based on your level. Take your time and answer thoughtfully.`}
            </p>
            {error && (
              <p className="text-red-600 text-sm mb-4">{error}</p>
            )}
            <button
              onClick={startQuiz}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl px-8 py-4 text-base font-bold text-white shadow-lg transition-all duration-300 hover:opacity-95 hover:scale-[1.02] disabled:cursor-not-allowed disabled:opacity-70 md:text-lg"
              style={{ backgroundColor: HEADER_BROWN }}
            >
              {loading ? (
                <>
                  <Loader2 className="w-5 h-5 animate-spin" />
                  {urdu ? "سوالات لوڈ ہو رہے ہیں..." : "Loading Questions..."}
                </>
              ) : (
                <>
                  {urdu ? "کوئز شروع کریں" : "Attempt Quiz"}
                  <ChevronRight className="w-5 h-5" />
                </>
              )}
            </button>
          </div>
        )}

        {step === "quiz" && (
          <div className="p-8 md:p-12">
            <h2 className="mb-6 text-xl font-bold text-stone-900 md:text-2xl">
              {urdu ? "کوئز:" : "Quiz:"} {subtopicTitle}
            </h2>
            <div className="space-y-8">
                {questions.map((q, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -10 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: i * 0.05 }}
                >
                  <p className="mb-1 text-sm font-semibold md:text-base" style={{ color: HEADER_BROWN }}>
                  {urdu ? "سوال" : "Question"} {i + 1} · {q.difficulty}
                  </p>
                  <p className="mb-3 text-base font-semibold text-stone-900 md:text-lg">{q.question}</p>
                  <textarea
                  value={answers[i]}
                  onChange={(e) => updateAnswer(i, e.target.value)}
                  placeholder={urdu ? "اپنا جواب یہاں لکھیں..." : "Type your answer here..."}
                  className="w-full min-h-[100px] resize-y rounded-xl border border-[#d9d0c1]/45 bg-[#fbf8f2] px-4 py-3 text-base text-stone-900 outline-none transition placeholder:text-stone-500 focus:border-[#25211c] focus:ring-2 focus:ring-[#25211c]/25 md:text-lg"
                  rows={4}
                  />
                </motion.div>
                ))}
            </div>
            {error && <p className="mt-4 text-sm text-red-600 md:text-base">{error}</p>}
            <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:gap-4">
              <button
                onClick={onClose}
                className="rounded-xl border border-[#d9d0c1]/50 bg-white px-6 py-3 text-base font-semibold text-stone-800 transition hover:bg-[#f7f3ea] md:text-lg"
              >
                {urdu ? "منسوخ کریں" : "Cancel"}
              </button>
              <button
                onClick={submitQuiz}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl px-6 py-3 text-base font-bold text-white transition hover:opacity-95 md:text-lg"
                style={{ backgroundColor: HEADER_BROWN }}
              >
                {urdu ? "کوئز جمع کریں" : "Submit Quiz"}
                <CheckCircle2 className="h-5 w-5 shrink-0" />
              </button>
            </div>
          </div>
        )}

        {step === "submitting" && (
          <div className="p-12 text-center">
            <Loader2 className="mx-auto mb-4 h-16 w-16 animate-spin" style={{ color: HEADER_BROWN }} />
            <p className="text-lg font-medium text-stone-700 md:text-xl">{urdu ? "آپ کا کوئز جمع کیا جا رہا ہے..." : "Submitting your quiz..."}</p>
          </div>
        )}

        {step === "done" && (
          <motion.div
            initial={{ scale: 0.9, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            className="p-8 md:p-12 text-center"
          >
            <div
              className="mx-auto mb-6 flex h-20 w-20 items-center justify-center rounded-full border border-[#d9d0c1]/35 bg-[#f7f3ea]"
            >
              <CheckCircle2 className="h-12 w-12" style={{ color: HEADER_BROWN }} />
            </div>
            <h2 className="mb-3 text-2xl font-bold text-stone-900 md:text-3xl">{urdu ? "کوئز جمع ہو گیا!" : "Quiz Submitted!"}</h2>
            <p className="mb-8 text-base text-stone-600 md:text-lg">
              {urdu ? "آپ کے جوابات محفوظ ہو گئے ہیں۔ بہت خوب!" : "Your answers have been saved. Great job completing this quiz!"}
            </p>
            <button
              onClick={onClose}
              className="rounded-xl px-8 py-3 text-base font-bold text-white transition hover:opacity-95 md:text-lg"
              style={{ backgroundColor: HEADER_BROWN }}
            >
              {urdu ? "بند کریں" : "Close"}
            </button>
          </motion.div>
        )}
      </motion.div>
    </motion.div>
  );
}
