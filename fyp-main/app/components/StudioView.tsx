"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { TutorMarkdown } from "@/components/TutorMarkdown";
import {
  ArrowUp,
  BookOpen,
  Calendar,
  ChevronDown,
  ClipboardCheck,
  Download,
  ExternalLink,
  FileText,
  HelpCircle,
  Library,
  Newspaper,
  PlayCircle,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  Wrench,
  Zap,
  PenLine,
  ListChecks,
} from "lucide-react";
import { getBackendBaseUrl } from "@/lib/backendUrl";
import { useAuth } from "@/contexts/AuthContext";

type TutorMode = "interactive_lesson" | "guided_diagnosis" | "concept_explanation" | "study_plan";
type Level = "Beginner" | "Intermediate" | "Advanced";
type Lang = "roman_urdu" | "en" | "ur";

interface AgentStatus {
  status: string;
  model: string;
  model_installed?: boolean;
  inference_engine?: string;
  orchestrator?: string;
  rag_document_count: number;
  rag_parent_count?: number;
  embed_model?: string;
  rerank_model?: string;
}

interface RetrievedSource {
  source: string;
  curriculum_body?: string;
  topic: string;
  citation?: string;
  rerank_score?: number;
}

interface RecommendedResource {
  type: string;
  title: string;
  source: string;
  url: string;
  origin?: string;
  retrieval_ms?: number;
  verify_ms?: number;
  link_status?: string;
  score?: number;
  search_total_ms?: number;
  stage_ms?: Record<string, number>;
}

interface FollowUpItem {
  question: string;
  answer: string;
  pending?: boolean;
}

interface QuizItem {
  question: string;
  answer: string;
  difficulty: string;
  knowledge_dimension: string;
}

const MODES: { id: TutorMode; title: string; desc: string; Icon: typeof BookOpen; label: string; placeholder: string }[] = [
  {
    id: "interactive_lesson",
    title: "Lesson",
    desc: "Learn a topic step by step",
    Icon: BookOpen,
    label: "What do you want to learn?",
    placeholder: "e.g. Testing a car battery and the charging system",
  },
  {
    id: "guided_diagnosis",
    title: "Fix a fault",
    desc: "Work through a workshop problem",
    Icon: Wrench,
    label: "Describe the problem",
    placeholder: "e.g. The starter only clicks and the engine will not crank",
  },
  {
    id: "concept_explanation",
    title: "Explain",
    desc: "Understand an idea clearly",
    Icon: HelpCircle,
    label: "What should be explained?",
    placeholder: "e.g. What does a relay do, and how do I test one?",
  },
  {
    id: "study_plan",
    title: "Study plan",
    desc: "A roadmap for a goal",
    Icon: Calendar,
    label: "What is your goal?",
    placeholder: "e.g. Auto electrics fundamentals in six weeks",
  },
];

const EXAMPLES: { text: string; mode: TutorMode }[] = [
  { text: "Test a car battery and the charging system", mode: "interactive_lesson" },
  { text: "The starter only clicks and the engine will not crank", mode: "guided_diagnosis" },
  { text: "What does a relay do, and how do I test one?", mode: "concept_explanation" },
  { text: "Auto electrics fundamentals in six weeks", mode: "study_plan" },
];

const TRACK_LABELS: Record<string, string> = {
  auto: "All curricula",
  tevta_3m: "TEVTA 3-month",
  tevta_6m: "TEVTA 6-month",
  tevta_1yr: "TEVTA 1-year",
  navttc_3m: "NAVTTC 3-month",
  navttc_6m: "NAVTTC 6-month",
  btec_l2: "BTEC Level 2",
  btec_l3: "BTEC Level 3",
};

const LANG_LABELS: Record<Lang, string> = { roman_urdu: "Roman Urdu", en: "English", ur: "اردو" };

const kindIcon = (type: string) => {
  const k = (type || "").toLowerCase();
  return k === "video" ? PlayCircle : k === "pdf" ? FileText : Newspaper;
};

const formatMs = (ms?: number) => (ms == null ? "—" : ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`);

const fieldClass =
  "w-full rounded-lg border border-stone-200 bg-white px-3 py-2.5 text-sm text-stone-900 placeholder:text-stone-400 shadow-sm transition focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20";

export default function StudioView() {
  const router = useRouter();
  const { user, isLoggedIn, isLoading: authLoading } = useAuth();

  // Profile comes from the learner's account and quiz results.
  const account = useMemo(() => {
    const u = (user || {}) as Record<string, unknown>;
    const lv = String(u.level || "easy").toLowerCase();
    const level: Level = lv === "advanced" || lv === "hard" ? "Advanced" : lv === "intermediate" ? "Intermediate" : "Beginner";
    const l = String(u.preferredLanguage || "english").toLowerCase();
    const language: Lang = l === "urdu" ? "ur" : l === "roman_urdu" ? "roman_urdu" : "en";
    const course = String(u.course || u.courseEnrolled || "");
    const track = course === "Course 1" ? "tevta_3m" : course === "Course 2" ? "tevta_6m" : course === "Course 3" ? "tevta_1yr" : "auto";
    const weak = typeof u.lastTopicJudgeSummary === "string" ? u.lastTopicJudgeSummary.trim() : "";
    const currentTopic = typeof u.currentTopic === "string" ? u.currentTopic.trim() : "";
    const first = String(u.firstName || u.name || "").trim().split(" ")[0];
    return { level, language, track, weak, currentTopic, first };
  }, [user]);

  const [skillLevel, setSkillLevel] = useState<Level>("Beginner");
  const [preferredLanguage, setPreferredLanguage] = useState<Lang>("en");
  const [courseTrack, setCourseTrack] = useState("auto");
  const [weaknesses, setWeaknesses] = useState("");
  const [strengths, setStrengths] = useState("");

  const [mode, setMode] = useState<TutorMode>("interactive_lesson");
  const [input, setInput] = useState("");
  const [asked, setAsked] = useState("");

  const [isLoading, setIsLoading] = useState(false);
  const [resultText, setResultText] = useState<string | null>(null);
  const [errorInfo, setErrorInfo] = useState<{ network: boolean; detail: string } | null>(null);
  const [evidenceSufficient, setEvidenceSufficient] = useState(true);
  const [sources, setSources] = useState<RetrievedSource[]>([]);
  const [resources, setResources] = useState<RecommendedResource[]>([]);
  const [followUps, setFollowUps] = useState<FollowUpItem[]>([]);
  const [followUpQuery, setFollowUpQuery] = useState("");
  const [isFollowUpLoading, setIsFollowUpLoading] = useState(false);
  const [quizItems, setQuizItems] = useState<QuizItem[] | null>(null);
  const [loadingQuiz, setLoadingQuiz] = useState(false);
  const [revealed, setRevealed] = useState<Record<number, boolean>>({});

  // Developer view: only with ?debug=1 in the address.
  const [debug, setDebug] = useState(false);
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [telemetry, setTelemetry] = useState<Record<string, any> | null>(null);
  const [maxRerankScore, setMaxRerankScore] = useState<number | null>(null);
  const [customProfile, setCustomProfile] = useState(false);

  const answerRef = useRef<HTMLDivElement>(null);
  const [elapsed, setElapsed] = useState(0);
  const API_BASE = getBackendBaseUrl();
  const activeMode = MODES.find((m) => m.id === mode)!;

  useEffect(() => {
    setDebug(new URLSearchParams(window.location.search).get("debug") === "1");
    const asked = new URLSearchParams(window.location.search).get("q");
    if (asked) setInput(asked.slice(0, 300));
  }, []);

  // Count seconds while an answer is being prepared, so a long wait never feels frozen.
  useEffect(() => {
    if (!isLoading) {
      setElapsed(0);
      return;
    }
    const timer = setInterval(() => setElapsed((n) => n + 1), 1000);
    return () => clearInterval(timer);
  }, [isLoading]);

  useEffect(() => {
    if (!debug) return;
    fetch(`${API_BASE}/api/pedagogical/status`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setStatus)
      .catch(() => setStatus(null));
  }, [debug, API_BASE]);

  // Guided learning is for signed-in learners, like Sparky and Assessment.
  useEffect(() => {
    if (!authLoading && (!isLoggedIn || !user?.sessionToken)) {
      router.replace(`/login?returnTo=${encodeURIComponent(`/tutor${window.location.search}`)}`);
    }
  }, [authLoading, isLoggedIn, user?.sessionToken, router]);

  useEffect(() => {
    if (customProfile || !isLoggedIn) return;
    setSkillLevel(account.level);
    setPreferredLanguage(account.language);
    setCourseTrack(account.track);
    setWeaknesses(account.weak);
    setStrengths("");
  }, [customProfile, isLoggedIn, account]);

  const studentProfile = () => ({
    skillLevel,
    preferredLanguage,
    courseTrack,
    weaknesses: weaknesses.split(",").map((w) => w.trim()).filter(Boolean),
    strengths: strengths.split(",").map((s) => s.trim()).filter(Boolean),
  });

  const buildPriorContext = (firstTurn: string, extras: { question: string; answer: string }[]) => {
    const parts = [firstTurn, ...extras.map((item) => `Student: ${item.question}\nTutor: ${item.answer}`)];
    return parts.join("\n\n").slice(-3000);
  };

  const handleGenerate = async () => {
    const text = input.trim();
    if (!text || isLoading) return;
    setAsked(text);
    setIsLoading(true);
    setResultText(null);
    setErrorInfo(null);
    setEvidenceSufficient(true);
    setMaxRerankScore(null);
    setTelemetry(null);
    setFollowUps([]);
    setFollowUpQuery("");
    setSources([]);
    setResources([]);
    setQuizItems(null);
    setRevealed({});

    const isLessonOrPlan = mode === "interactive_lesson" || mode === "study_plan";
    try {
      const endpoint = isLessonOrPlan ? `${API_BASE}/api/pedagogical/lesson-plan` : `${API_BASE}/api/pedagogical/explain`;
      const payload = isLessonOrPlan
        ? { topic: text, mode, course_track: courseTrack, student_profile: studentProfile(), include_resources: true }
        : { query: text, mode, course_track: courseTrack, student_profile: studentProfile(), is_follow_up: false, include_resources: true };
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (typeof data.evidence_sufficient === "boolean") setEvidenceSufficient(data.evidence_sufficient);
      if (typeof data.max_rerank_score === "number") setMaxRerankScore(data.max_rerank_score);
      if (data.telemetry) setTelemetry(data.telemetry);
      const output = data.response || data.lesson_plan;
      if (output) {
        setResultText(output);
        setSources(data.retrieved_sources || []);
        setResources(data.recommended_resources || []);
        setTimeout(() => answerRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 120);
      } else {
        setErrorInfo({ network: false, detail: String(data.error || "Unknown error") });
      }
    } catch (err: any) {
      setErrorInfo({ network: true, detail: String(err?.message || err) });
    } finally {
      setIsLoading(false);
    }
  };

  const handleFollowUp = async () => {
    const question = followUpQuery.trim();
    if (!question || !resultText || isFollowUpLoading || isLoading) return;
    const prior = buildPriorContext(resultText, followUps.filter((item) => !item.pending && item.answer));
    setIsFollowUpLoading(true);
    setFollowUpQuery("");
    setFollowUps((prev) => [...prev, { question, answer: "", pending: true }]);
    try {
      const res = await fetch(`${API_BASE}/api/pedagogical/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: question,
          topic: asked,
          course_track: courseTrack,
          student_profile: studentProfile(),
          is_follow_up: true,
          prior_context: prior,
        }),
      });
      const data = await res.json();
      const answer = String(data.response || data.lesson_plan || "").trim();
      setFollowUps((prev) =>
        prev.map((item) =>
          item.pending && item.question === question
            ? { question, answer: answer || "Sorry, the tutor could not answer that. Please try again.", pending: false }
            : item
        )
      );
      if (data.retrieved_sources?.length) setSources(data.retrieved_sources);
      if (answer && data.recommended_resources?.length) setResources(data.recommended_resources);
    } catch {
      setFollowUps((prev) =>
        prev.map((item) =>
          item.pending && item.question === question
            ? { question, answer: "We could not reach the tutor. Please try again.", pending: false }
            : item
        )
      );
    } finally {
      setIsFollowUpLoading(false);
    }
  };

  const handleQuiz = async () => {
    if (quizItems || loadingQuiz) return;
    setLoadingQuiz(true);
    try {
      const res = await fetch(`${API_BASE}/api/pedagogical/quick-quiz`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ topic: asked, skill_level: skillLevel }),
      });
      const data = await res.json();
      setQuizItems(data.questions || []);
    } catch {
      setQuizItems([]);
    } finally {
      setLoadingQuiz(false);
    }
  };

  const handleSaveCard = () => {
    if (!resultText) return;
    const cites = sources.map((s) => `- ${s.citation || s.source}: ${s.topic}`).join("\n");
    const md = `# Workshop Quick-Reference Card\n\n- **Topic:** ${asked}\n- **Level:** ${skillLevel}\n\n---\n\n${resultText}\n\n---\n\n## Based on\n${cites || "- Curriculum material"}\n`;
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `workshop-card-${skillLevel.toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const startNew = () => {
    setResultText(null);
    setErrorInfo(null);
    setFollowUps([]);
    setSources([]);
    setResources([]);
    setQuizItems(null);
    setInput("");
    setAsked("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  if (authLoading || !isLoggedIn || !user?.sessionToken) {
    return (
      <div className="flex min-h-[60vh] flex-col text-stone-900">
        <div className="flex flex-1 items-center justify-center px-5 py-20">
          {authLoading ? (
            <div className="animate-pulse text-sm text-stone-500">Loading…</div>
          ) : (
            <div className="max-w-md text-center">
              <span className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 ring-1 ring-brand-100">
                <Sparkles className="h-6 w-6 text-brand-700" />
              </span>
              <h1 className="mt-5 text-2xl font-bold text-brand-900">Sign in to start learning</h1>
              <p className="mt-2 text-sm leading-relaxed text-stone-600">
                Guided learning uses your level, language and quiz results to teach you at the right pace.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-3">
                <Link href="/login?returnTo=/tutor" className="rounded-xl bg-brand-800 px-6 py-3 text-sm font-semibold text-white shadow-lg shadow-brand-900/20 transition hover:bg-brand-700">
                  Sign in
                </Link>
                <Link href="/register" className="rounded-xl border border-stone-300 bg-white px-6 py-3 text-sm font-semibold text-stone-800 transition hover:bg-brand-50">
                  Create account
                </Link>
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  const hasConversation = isLoading || !!resultText || !!errorInfo;
  const chips = [
    { label: skillLevel, tone: "bg-brand-800 text-white" },
    { label: LANG_LABELS[preferredLanguage], tone: "bg-stone-100 text-stone-700" },
    { label: TRACK_LABELS[courseTrack] || "All curricula", tone: "bg-stone-100 text-stone-700" },
  ];

  return (
    <div className="flex flex-col text-stone-900">
      <main className="mx-auto w-full max-w-3xl flex-1 px-5 pb-24 pt-10 sm:px-6">
        {/* Greeting */}
        <header className="rise-in">
          <span className="section-eyebrow">Lessons &amp; answers</span>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-brand-900 sm:text-4xl">
            {account.first ? `Hi ${account.first}, what would you like to learn today?` : "What would you like to learn today?"}
          </h1>
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {chips.map((c) => (
              <span key={c.label} className={`rounded-full px-3 py-1 text-xs font-semibold ${c.tone}`}>
                {c.label}
              </span>
            ))}
            {account.weak && (
              <span className="max-w-xs truncate rounded-full bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800 ring-1 ring-amber-200" title={account.weak}>
                Working on: {account.weak}
              </span>
            )}
            <Link href="/dashboard" className="text-xs font-semibold text-brand-700 hover:underline">
              Change
            </Link>
          </div>
        </header>

        {/* Composer */}
        <section className="rise-in rise-in-1 mt-7 rounded-2xl border border-stone-200 bg-white p-4 shadow-xl shadow-brand-900/5 sm:p-5">
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="What do you want to do?">
            {MODES.map(({ id, title, Icon }) => (
              <button
                key={id}
                type="button"
                role="tab"
                aria-selected={mode === id}
                onClick={() => setMode(id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-semibold transition ${
                  mode === id ? "bg-brand-800 text-white shadow-sm" : "bg-stone-100 text-stone-600 hover:bg-brand-50 hover:text-brand-800"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {title}
              </button>
            ))}
          </div>

          <label htmlFor="ask" className="mb-2 mt-4 block text-sm font-medium text-stone-600">
            {activeMode.label}
          </label>
          <div className="flex items-end gap-3">
            <textarea
              id="ask"
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault();
                  handleGenerate();
                }
              }}
              placeholder={activeMode.placeholder}
              className="min-h-[3.5rem] flex-1 resize-none rounded-xl border border-stone-200 bg-stone-50/60 px-4 py-3 text-[15px] text-stone-900 placeholder:text-stone-400 transition focus:border-brand-500 focus:bg-white focus:outline-none focus:ring-4 focus:ring-brand-100"
            />
            <button
              type="button"
              onClick={handleGenerate}
              disabled={isLoading || !input.trim()}
              aria-label="Start"
              className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-800 to-brand-700 text-white shadow-lg shadow-brand-900/25 transition hover:shadow-xl disabled:cursor-not-allowed disabled:opacity-40"
            >
              {isLoading ? <RefreshCw className="h-5 w-5 animate-spin" /> : <ArrowUp className="h-5 w-5" />}
            </button>
          </div>

          {!hasConversation && (
            <div className="mt-4 flex flex-wrap gap-2">
              <span className="w-full text-xs font-semibold uppercase tracking-wider text-stone-400">Try one of these</span>
              {EXAMPLES.map((ex) => (
                <button
                  key={ex.text}
                  type="button"
                  onClick={() => {
                    setMode(ex.mode);
                    setInput(ex.text);
                  }}
                  className="rounded-full border border-stone-200 bg-white px-3.5 py-1.5 text-left text-sm text-stone-600 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-800"
                >
                  {ex.text}
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Developer-only profile override */}
        {debug && (
          <div className="mt-4 rounded-xl border border-dashed border-stone-300 bg-stone-50 p-4 text-xs">
            <button type="button" onClick={() => setCustomProfile((v) => !v)} className="flex w-full items-center justify-between font-semibold text-stone-600">
              Developer: override learner profile
              <ChevronDown className={`h-3.5 w-3.5 transition-transform ${customProfile ? "rotate-180" : ""}`} />
            </button>
            {customProfile && (
              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                <select value={skillLevel} onChange={(e) => setSkillLevel(e.target.value as Level)} className={fieldClass}>
                  {["Beginner", "Intermediate", "Advanced"].map((l) => <option key={l}>{l}</option>)}
                </select>
                <select value={preferredLanguage} onChange={(e) => setPreferredLanguage(e.target.value as Lang)} className={fieldClass}>
                  {(Object.keys(LANG_LABELS) as Lang[]).map((l) => <option key={l} value={l}>{LANG_LABELS[l]}</option>)}
                </select>
                <select value={courseTrack} onChange={(e) => setCourseTrack(e.target.value)} className={fieldClass}>
                  {Object.entries(TRACK_LABELS).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                </select>
                <input value={weaknesses} onChange={(e) => setWeaknesses(e.target.value)} className={fieldClass} placeholder="Struggles (comma separated)" />
                <input value={strengths} onChange={(e) => setStrengths(e.target.value)} className={`${fieldClass} sm:col-span-2`} placeholder="Strengths (comma separated)" />
              </div>
            )}
          </div>
        )}

        {/* Conversation */}
        {hasConversation && (
          <div ref={answerRef} className="mt-10 scroll-mt-24 space-y-8">
            {/* what was asked */}
            <div className="flex justify-end">
              <div className="max-w-[90%] rounded-2xl rounded-ee-md bg-brand-800 px-5 py-3 text-[15px] leading-relaxed text-white shadow-md">
                {asked}
              </div>
            </div>

            {/* answer */}
            <article className="flex gap-3.5">
              <span className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-800 shadow-sm">
                <Zap className="h-[18px] w-[18px] fill-spark-500 text-spark-500" strokeWidth={1.5} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="mb-2 text-xs font-bold uppercase tracking-wider text-brand-600">Sparky</p>

                {isLoading ? (
                  <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
                    <div className="flex items-center justify-between gap-3 text-sm font-semibold text-stone-800">
                      <span className="flex items-center gap-3">
                        <RefreshCw className="h-4 w-4 animate-spin text-brand-600" />
                        Preparing your answer…
                      </span>
                      <span className="font-mono text-xs font-normal text-stone-400">{elapsed}s</span>
                    </div>
                    <ul className="mt-4 space-y-2.5 text-sm text-stone-500">
                      <li className="flex items-center gap-2.5"><Search className="h-4 w-4 text-brand-500" /> Looking through the curriculum</li>
                      <li className="flex items-center gap-2.5"><ListChecks className="h-4 w-4 text-brand-500" /> Choosing what fits {skillLevel === "Intermediate" || skillLevel === "Advanced" ? "an" : "a"} {skillLevel.toLowerCase()} learner</li>
                      <li className="flex items-center gap-2.5"><PenLine className="h-4 w-4 text-brand-500" /> Writing your answer and finding resources</li>
                    </ul>
                    {elapsed >= 20 && (
                      <p className="mt-4 rounded-lg bg-brand-50 px-3.5 py-2.5 text-xs leading-relaxed text-brand-800">
                        Still working. Detailed answers can take a minute or two. You can stay on this page.
                      </p>
                    )}
                    <div className="mt-5 space-y-2" aria-hidden="true">
                      <div className="h-2.5 w-11/12 animate-pulse rounded-full bg-stone-100" />
                      <div className="h-2.5 w-10/12 animate-pulse rounded-full bg-stone-100" />
                      <div className="h-2.5 w-7/12 animate-pulse rounded-full bg-stone-100" />
                    </div>
                  </div>
                ) : errorInfo && !resultText ? (
                  <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-6">
                    <div className="flex items-start gap-3">
                      <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
                      <div>
                        <p className="font-semibold text-stone-900">We could not prepare your answer</p>
                        <p className="mt-1.5 text-sm leading-relaxed text-stone-600">
                          {errorInfo.network
                            ? "We could not reach the tutor. Please check your connection and try again."
                            : "Something went wrong while preparing this answer. Try again, rephrase your question, or switch your answer language to English from your dashboard."}
                        </p>
                        {debug && <p className="mt-3 break-words rounded-lg bg-white px-3 py-2 font-mono text-[11px] text-stone-500 ring-1 ring-amber-200">{errorInfo.detail}</p>}
                        <button
                          type="button"
                          onClick={handleGenerate}
                          className="mt-4 inline-flex items-center gap-2 rounded-lg bg-brand-800 px-4 py-2 text-sm font-semibold text-white transition hover:bg-brand-700"
                        >
                          <RefreshCw className="h-4 w-4" />
                          Try again
                        </button>
                      </div>
                    </div>
                  </div>
                ) : resultText ? (
                  <div className="space-y-6">
                    <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8">
                      {!evidenceSufficient && (
                        <div className="mb-5 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-sm text-amber-900">
                          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                          <span>This question is outside what the curriculum covers well, so the tutor is being careful instead of guessing.</span>
                        </div>
                      )}
                      <div className="tutor-prose text-[15px]">
                        <TutorMarkdown>{resultText}</TutorMarkdown>
                      </div>

                      {sources.length > 0 && (
                        <details className="group mt-6 border-t border-stone-100 pt-4 text-sm">
                          <summary className="flex cursor-pointer list-none items-center gap-1.5 font-medium text-stone-500 transition hover:text-brand-700">
                            <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" />
                            Based on {sources.length} curriculum {sources.length === 1 ? "source" : "sources"}
                          </summary>
                          <ul className="mt-3 space-y-1.5 text-stone-600">
                            {sources.map((s, i) => (
                              <li key={i} className="flex gap-2">
                                <span className="mt-2 h-1 w-1 shrink-0 rounded-full bg-brand-400" />
                                <span>
                                  <span className="font-medium text-stone-800">{s.citation || s.source}</span>
                                  {s.topic ? `: ${s.topic}` : ""}
                                </span>
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </div>

                    {/* Go deeper: right under the answer */}
                    {resources.length > 0 && (
                      <section>
                        <div className="mb-3 flex items-center gap-2">
                          <Library className="h-4 w-4 text-brand-600" />
                          <h2 className="text-sm font-bold text-stone-900">Go deeper</h2>
                          <span className="text-sm text-stone-400">Picked for your level</span>
                        </div>
                        <div className="grid gap-3 sm:grid-cols-3">
                          {resources.map((r, idx) => {
                            const Icon = kindIcon(r.type);
                            return (
                              <a
                                key={`${r.url}-${idx}`}
                                href={r.url}
                                target="_blank"
                                rel="noreferrer"
                                className="card-surface group flex flex-col p-4"
                              >
                                <span className="flex items-center justify-between">
                                  <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 text-brand-700 ring-1 ring-brand-100">
                                    <Icon className="h-5 w-5" />
                                  </span>
                                  <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-stone-600">{r.type}</span>
                                </span>
                                <span className="mt-3 line-clamp-3 text-sm font-semibold leading-snug text-stone-900">{r.title}</span>
                                <span className="mt-1.5 flex items-center gap-1 text-xs text-stone-500">
                                  <span className="truncate">{r.source}</span>
                                  <ExternalLink className="h-3 w-3 shrink-0 opacity-0 transition group-hover:opacity-100" />
                                </span>
                                {debug && (
                                  <span className="mt-2 font-mono text-[10px] text-stone-400">
                                    {r.origin} · found {formatMs(r.retrieval_ms)} · check {r.verify_ms === 0 ? "remembered" : formatMs(r.verify_ms)}
                                  </span>
                                )}
                              </a>
                            );
                          })}
                        </div>
                      </section>
                    )}

                    {/* actions */}
                    <div className="flex flex-wrap items-center gap-2.5">
                      <button
                        type="button"
                        onClick={handleQuiz}
                        disabled={loadingQuiz || !!quizItems}
                        className="inline-flex items-center gap-2 rounded-xl bg-brand-800 px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-brand-900/15 transition hover:bg-brand-700 disabled:opacity-60"
                      >
                        {loadingQuiz ? <RefreshCw className="h-4 w-4 animate-spin" /> : <ClipboardCheck className="h-4 w-4" />}
                        Test yourself
                      </button>
                      <button
                        type="button"
                        onClick={handleSaveCard}
                        className="inline-flex items-center gap-2 rounded-xl border border-stone-200 bg-white px-4 py-2.5 text-sm font-semibold text-stone-700 transition hover:border-brand-300 hover:bg-brand-50"
                      >
                        <Download className="h-4 w-4" />
                        Save as card
                      </button>
                      <button type="button" onClick={startNew} className="ms-auto text-sm font-semibold text-stone-500 transition hover:text-brand-700">
                        Ask something new
                      </button>
                    </div>

                    {/* practice questions */}
                    {quizItems && (
                      <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
                        <h2 className="text-sm font-bold text-stone-900">Test yourself</h2>
                        <p className="mt-1 text-sm text-stone-500">Try each question in your own words, then check the answer.</p>
                        {quizItems.length === 0 ? (
                          <p className="mt-4 text-sm text-stone-500">There are no practice questions for this topic yet.</p>
                        ) : (
                          <ol className="mt-4 space-y-3">
                            {quizItems.map((q, idx) => (
                              <li key={idx} className="rounded-xl border border-stone-200 bg-stone-50/60 p-4">
                                <p className="text-sm font-semibold text-stone-900">
                                  <span className="me-2 text-brand-600">{idx + 1}.</span>
                                  {q.question}
                                </p>
                                <button
                                  type="button"
                                  onClick={() => setRevealed((prev) => ({ ...prev, [idx]: !prev[idx] }))}
                                  className="mt-2 text-xs font-semibold text-brand-700 hover:underline"
                                >
                                  {revealed[idx] ? "Hide answer" : "Show answer"}
                                </button>
                                {revealed[idx] && <p className="mt-2 rounded-lg border border-stone-200 bg-white p-3 text-sm leading-relaxed text-stone-700">{q.answer}</p>}
                              </li>
                            ))}
                          </ol>
                        )}
                      </section>
                    )}

                    {/* follow-ups */}
                    {followUps.map((item, idx) => (
                      <div key={idx} className="space-y-4">
                        <div className="flex justify-end">
                          <div className="max-w-[90%] whitespace-pre-wrap rounded-2xl rounded-ee-md bg-brand-800 px-5 py-3 text-[15px] leading-relaxed text-white shadow-md">
                            {item.question}
                          </div>
                        </div>
                        <div className="flex gap-3.5">
                          <span className="mt-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-800">
                            <Zap className="h-[18px] w-[18px] fill-spark-500 text-spark-500" strokeWidth={1.5} />
                          </span>
                          <div className="min-w-0 flex-1 rounded-2xl border border-stone-200 bg-white p-5 shadow-sm">
                            {item.pending ? (
                              <p className="flex items-center gap-2 text-sm text-stone-500">
                                <RefreshCw className="h-4 w-4 animate-spin" />
                                Thinking…
                              </p>
                            ) : (
                              <div className="tutor-prose text-[15px]">
                                <TutorMarkdown>{item.answer}</TutorMarkdown>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}

                    {/* follow-up composer */}
                    <div className="sticky bottom-4 z-10">
                      <div className="flex items-end gap-3 rounded-2xl border border-stone-200 bg-white/95 p-3 shadow-2xl shadow-brand-900/10 backdrop-blur">
                        <textarea
                          rows={1}
                          value={followUpQuery}
                          onChange={(e) => setFollowUpQuery(e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" && !e.shiftKey) {
                              e.preventDefault();
                              handleFollowUp();
                            }
                          }}
                          disabled={isFollowUpLoading}
                          placeholder="Ask a follow-up, or tell the tutor what you measured…"
                          className="max-h-32 min-h-[2.75rem] flex-1 resize-none bg-transparent px-2 py-2.5 text-[15px] text-stone-900 placeholder:text-stone-400 focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={handleFollowUp}
                          disabled={isFollowUpLoading || !followUpQuery.trim()}
                          aria-label="Send"
                          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand-800 text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-40"
                        >
                          <ArrowUp className="h-5 w-5" />
                        </button>
                      </div>
                    </div>
                  </div>
                ) : null}
              </div>
            </article>
          </div>
        )}

        {/* Developer details */}
        {debug && (
          <dl className="mt-10 grid gap-x-6 gap-y-2 rounded-xl border border-stone-200 bg-stone-50 p-4 text-xs sm:grid-cols-2">
            {[
              ["Model", status?.model],
              ["Engine", status?.inference_engine],
              ["Orchestrator", status?.orchestrator],
              ["Indexed passages", status ? String(status.rag_document_count) : undefined],
              ["Best evidence match", maxRerankScore !== null ? `${(maxRerankScore * 100).toFixed(1)}%` : undefined],
              ["Resource search", resources[0]?.search_total_ms != null ? formatMs(resources[0].search_total_ms) : undefined],
              ["Last response", telemetry?.tokens_per_sec ? `${telemetry.generated_tokens} tokens, ${telemetry.tokens_per_sec} tok/s` : undefined],
            ]
              .filter(([, v]) => v)
              .map(([k, v]) => (
                <div key={k as string} className="flex justify-between gap-3 border-b border-stone-200/70 pb-1.5">
                  <dt className="text-stone-500">{k}</dt>
                  <dd className="font-mono text-stone-800">{v}</dd>
                </div>
              ))}
          </dl>
        )}

        <p className="mt-10 text-center text-xs text-stone-400">
          Answers are written by AI from curriculum material and can contain mistakes. Always follow workshop safety rules.
        </p>
      </main>

    </div>
  );
}
