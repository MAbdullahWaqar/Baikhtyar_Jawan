"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import {
  BookOpen,
  Cpu,
  Wrench,
  CheckCircle2,
  Sparkles,
  Layers,
  Database,
  ExternalLink,
  RefreshCw,
  HelpCircle,
  MessageCircle,
  Calendar,
  Download,
  ClipboardCheck,
  ShieldAlert,
  Clock,
} from "lucide-react";
import { getBackendBaseUrl } from "@/lib/backendUrl";

interface AgentStatus {
  status: string;
  model: string;
  ollama_online?: boolean;
  model_installed?: boolean;
  rag_document_count: number;
  rag_parent_count?: number;
  rag_collection: string;
  embed_model?: string;
  rerank_model?: string;
  purely_dynamic?: boolean;
}

interface RetrievedSource {
  source: string;
  curriculum_body?: string;
  course_track?: string;
  topic: string;
  page?: string;
  citation?: string;
  rerank_score?: number;
  merged_from_parent?: boolean;
  snippet?: string;
}

interface RecommendedResource {
  type: string;
  title: string;
  source: string;
  url: string;
  // Provenance and timing from the resource agent (optional for older responses).
  origin?: string;
  provider?: string;
  retrieval_ms?: number;
  verify_ms?: number;
  link_status?: string;
  score?: number;
  search_total_ms?: number;
  routing?: string;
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
  topic: string;
}

type TutorMode = "interactive_lesson" | "guided_diagnosis" | "concept_explanation" | "study_plan";

const ORIGIN_LABELS: Record<string, { label: string; style: string }> = {
  catalogue: { label: "Catalogue", style: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  curriculum_index: { label: "Curriculum transcripts", style: "bg-teal-100 text-teal-800 border-teal-200" },
  web_cache: { label: "Cache", style: "bg-slate-200 text-slate-800 border-slate-300" },
  tavily: { label: "Tavily", style: "bg-sky-100 text-sky-800 border-sky-200" },
  wikipedia: { label: "Wikipedia", style: "bg-indigo-100 text-indigo-800 border-indigo-200" },
  youtube: { label: "YouTube API", style: "bg-rose-100 text-rose-800 border-rose-200" },
  ddgs: { label: "Search engine (DDGS)", style: "bg-amber-100 text-amber-800 border-amber-200" },
  searxng: { label: "Search engine (SearXNG)", style: "bg-orange-100 text-orange-800 border-orange-200" },
};

const ROUTING_LABELS: Record<string, string> = {
  local_only: "Answered from the catalogue",
  web_supplement: "Catalogue + web",
  web_only: "Web only",
};

const formatMs = (ms?: number) =>
  ms == null ? "—" : ms >= 1000 ? `${(ms / 1000).toFixed(2)} s` : `${Math.round(ms)} ms`;

function originBadge(r: RecommendedResource) {
  const key = r.origin || "";
  const known = ORIGIN_LABELS[key];
  if (key === "web_cache") {
    const from = ORIGIN_LABELS[r.provider || ""]?.label || r.provider || "web";
    return { label: `Cache (from ${from})`, style: ORIGIN_LABELS.web_cache.style };
  }
  return known || { label: key || r.source || "Unknown", style: "bg-slate-100 text-slate-700 border-slate-200" };
}

function AgentResourcePanel({ resources }: { resources: RecommendedResource[] }) {
  const summary = resources[0];
  const stages = summary?.stage_ms || {};
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/40 p-4 space-y-3">
      <div className="flex items-start justify-between gap-3 flex-wrap">
        <div>
          <h4 className="text-xs font-bold text-slate-900">Resource Agent (Local-First Catalogue + Web)</h4>
          <p className="text-[11px] text-slate-500 mt-0.5">
            {summary?.routing ? ROUTING_LABELS[summary.routing] || summary.routing : "Catalogue → cache → web → filter → rank → select → verify"}
          </p>
        </div>
        <span className="shrink-0 text-[10px] font-mono font-semibold px-2 py-1 rounded-full flex items-center gap-1 bg-indigo-100 text-indigo-800">
          <Clock className="w-3 h-3" />
          Total {formatMs(summary?.search_total_ms)}
        </span>
      </div>
      {Object.keys(stages).length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {Object.entries(stages).map(([stage, ms]) => (
            <span key={stage} className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-white border border-slate-200 text-slate-600">
              {stage.replace(/_/g, " ")}: {formatMs(ms)}
            </span>
          ))}
        </div>
      )}
      {resources.length === 0 ? (
        <p className="text-xs text-slate-400">No resources for this turn.</p>
      ) : (
        <div className="grid grid-cols-1 gap-2">
          {resources.map((r, idx) => {
            const badge = originBadge(r);
            return (
              <div key={`${r.url}-${idx}`} className="p-3 bg-white border border-slate-200 rounded-lg flex items-start justify-between gap-3">
                <div className="space-y-1.5 min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-slate-900 text-white">
                      {r.type}
                    </span>
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${badge.style}`}>
                      {badge.label}
                    </span>
                  </div>
                  <h5 className="text-xs font-bold text-slate-900 break-words">{r.title}</h5>
                  <p className="text-[11px] text-slate-500 break-all">{r.source}</p>
                  <p className="text-[10px] font-mono text-slate-600 flex flex-wrap gap-x-3 gap-y-0.5">
                    <span>found in {formatMs(r.retrieval_ms)}</span>
                    <span>
                      link check {r.verify_ms == null ? "—" : r.verify_ms === 0 ? "remembered" : formatMs(r.verify_ms)}
                      {r.link_status ? ` (${r.link_status})` : ""}
                    </span>
                    {r.score != null && <span>score {r.score.toFixed(2)}</span>}
                  </p>
                </div>
                <a
                  href={r.url}
                  target="_blank"
                  rel="noreferrer"
                  className="p-2 text-indigo-600 hover:bg-slate-50 rounded-lg border border-transparent hover:border-slate-200 shrink-0"
                >
                  <ExternalLink className="w-4 h-4" />
                </a>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

export default function PedagogicalDemoPage() {
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);

  // Module 1 Student Profile Inputs
  const [skillLevel, setSkillLevel] = useState<"Beginner" | "Intermediate" | "Advanced">("Beginner");
  const [preferredLanguage, setPreferredLanguage] = useState<"roman_urdu" | "en" | "ur">("roman_urdu");
  const [courseTrack, setCourseTrack] = useState<string>("auto");
  const [weaknesses, setWeaknesses] = useState("Multimeter settings, Voltage drop testing");
  const [strengths, setStrengths] = useState("Basic safety, Tool identification");

  // Dynamic Tutoring Mode & Input State
  const [mode, setMode] = useState<TutorMode>("interactive_lesson");
  const [topic, setTopic] = useState("Testing Car Battery Voltage and Alternator Charging System");
  const [query, setQuery] = useState(
    "Starter motor sirf click karta hai lekin engine crank nahi hota. Multimeter se kaise troubleshoot karein?"
  );

  const [isLoading, setIsLoading] = useState(false);
  const [isFollowUpLoading, setIsFollowUpLoading] = useState(false);
  const [resultText, setResultText] = useState<string | null>(null);
  const [followUps, setFollowUps] = useState<FollowUpItem[]>([]);
  const [followUpQuery, setFollowUpQuery] = useState("");
  const [sources, setSources] = useState<RetrievedSource[]>([]);
  const [resources, setResources] = useState<RecommendedResource[]>([]);
  const [classifiedIntent, setClassifiedIntent] = useState<string | null>(null);
  const [evidenceSufficient, setEvidenceSufficient] = useState<boolean>(true);
  const [maxRerankScore, setMaxRerankScore] = useState<number | null>(null);
  const [telemetry, setTelemetry] = useState<Record<string, any> | null>(null);
  const [activeTab, setActiveTab] = useState<"content" | "sources" | "resources" | "quiz">("content");

  // Quick Bloom Self-Check Quiz
  const [quizItems, setQuizItems] = useState<QuizItem[]>([]);
  const [loadingQuiz, setLoadingQuiz] = useState(false);
  const [revealedQuiz, setRevealedQuiz] = useState<Record<number, boolean>>({});
  const outputRef = useRef<HTMLDivElement>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chatRef.current) return;
    chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [followUps, isFollowUpLoading]);

  const API_BASE = getBackendBaseUrl();

  const checkStatus = async () => {
    setLoadingStatus(true);
    try {
      const res = await fetch(`${API_BASE}/api/pedagogical/status`);
      if (res.ok) {
        const data = await res.json();
        setStatus(data);
      } else {
        setStatus(null);
      }
    } catch {
      setStatus(null);
    } finally {
      setLoadingStatus(false);
    }
  };

  useEffect(() => {
    checkStatus();
  }, [API_BASE]);

  const studentProfile = () => ({
    skillLevel,
    preferredLanguage,
    courseTrack,
    weaknesses: weaknesses.split(",").map((w) => w.trim()).filter(Boolean),
    strengths: strengths.split(",").map((s) => s.trim()).filter(Boolean),
  });

  const applyResourceComparison = (data: any, overwriteEmpty: boolean) => {
    // The merged tutor returns one list, `recommended_resources`; the old split keys are a fallback.
    const primary = data.recommended_resources;
    if (Array.isArray(primary) && (primary.length > 0 || overwriteEmpty)) {
      setResourcesTavily(primary);
      setResourcesQwen([]);
      return;
    }
    const tavily = data.recommended_resources_tavily;
    const qwen = data.recommended_resources_qwen;
    if (Array.isArray(tavily) && (tavily.length > 0 || overwriteEmpty)) {
      setResourcesTavily(tavily);
      setLatencyTavily(
        typeof data.resource_latency_tavily_s === "number" ? data.resource_latency_tavily_s : null
      );
    }
    if (Array.isArray(qwen) && (qwen.length > 0 || overwriteEmpty)) {
      setResourcesQwen(qwen);
      setLatencyQwen(
        typeof data.resource_latency_qwen_s === "number" ? data.resource_latency_qwen_s : null
      );
    }
  };

  const buildPriorContext = (
    firstTurn: string,
    extras: { question: string; answer: string }[]
  ) => {
    const parts = [firstTurn, ...extras.map((item) => `Student: ${item.question}\nTutor: ${item.answer}`)];
    return parts.join("\n\n").slice(-3000);
  };

  const handleGenerate = async () => {
    setIsLoading(true);
    setResultText(null);
    setClassifiedIntent(null);
    setEvidenceSufficient(true);
    setMaxRerankScore(null);
    setTelemetry(null);
    setFollowUps([]);
    setFollowUpQuery("");
    setSources([]);
    setResources([]);
    setQuizItems([]);
    setRevealedQuiz({});
    setActiveTab("content");

    const profile = studentProfile();
    const isLessonOrPlan = mode === "interactive_lesson" || mode === "study_plan";

    try {
      const endpoint = isLessonOrPlan
        ? `${API_BASE}/api/pedagogical/lesson-plan`
        : `${API_BASE}/api/pedagogical/explain`;
      const payload = isLessonOrPlan
        ? { topic, mode, course_track: courseTrack, student_profile: profile, include_resources: true }
        : { query, mode, course_track: courseTrack, student_profile: profile, is_follow_up: false, include_resources: true };

      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (data.intent) setClassifiedIntent(data.intent);
      if (typeof data.evidence_sufficient === "boolean") setEvidenceSufficient(data.evidence_sufficient);
      if (typeof data.max_rerank_score === "number") setMaxRerankScore(data.max_rerank_score);
      if (data.telemetry) setTelemetry(data.telemetry);

      const output = data.response || data.lesson_plan;
      if (output) {
        setResultText(output);
        setSources(data.retrieved_sources || []);
        setResources(data.recommended_resources || []);
      } else {
        setResultText("Error generating response: " + (data.error || "Unknown error"));
      }
    } catch (err: any) {
      setResultText("Network error: " + err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleFollowUp = async () => {
    const question = followUpQuery.trim();
    if (!question || !resultText || isFollowUpLoading || isLoading) return;

    const prior = buildPriorContext(
      resultText,
      followUps.filter((item) => !item.pending && item.answer)
    );

    setIsFollowUpLoading(true);
    setFollowUpQuery("");
    setFollowUps((prev) => [...prev, { question, answer: "", pending: true }]);

    try {
      const res = await fetch(`${API_BASE}/api/pedagogical/explain`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: question,
          topic: mode === "interactive_lesson" || mode === "study_plan" ? topic : query,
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
            ? {
                question,
                answer: answer || "Error answering follow-up: " + (data.error || "Empty tutor response"),
                pending: false,
              }
            : item
        )
      );
      if (data.retrieved_sources?.length) setSources(data.retrieved_sources);
      if (answer && data.recommended_resources?.length) setResources(data.recommended_resources);
    } catch (err: any) {
      setFollowUps((prev) =>
        prev.map((item) =>
          item.pending && item.question === question
            ? { question, answer: "Network error: " + err.message, pending: false }
            : item
        )
      );
    } finally {
      setIsFollowUpLoading(false);
    }
  };

  const handleLoadQuickQuiz = async () => {
    setActiveTab("quiz");
    if (quizItems.length > 0 || loadingQuiz) return;
    setLoadingQuiz(true);
    try {
      const res = await fetch(`${API_BASE}/api/pedagogical/quick-quiz`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: mode === "interactive_lesson" || mode === "study_plan" ? topic : query,
          skill_level: skillLevel,
        }),
      });
      const data = await res.json();
      setQuizItems(data.questions || []);
    } catch {
      setQuizItems([]);
    } finally {
      setLoadingQuiz(false);
    }
  };

  const handleExportPocketCard = () => {
    if (!resultText) return;
    const title = mode === "interactive_lesson" || mode === "study_plan" ? topic : query;
    const cites = sources
      .map((s) => `- ${s.citation || s.source} — ${s.topic} (relevance ${((s.rerank_score || 0) * 100).toFixed(0)}%)`)
      .join("\n");
    const md = `# Workshop Quick-Reference Card\n\n- **Topic:** ${title}\n- **Level:** ${skillLevel} | **Track:** ${courseTrack} | **Language:** ${preferredLanguage}\n- **Generated by:** Local ${status?.model || "gemma4:12b-it-qat"} (LlamaIndex Hybrid + BGE-M3 Reranker)\n\n---\n\n${resultText}\n\n---\n\n## Verified Curriculum Sources\n${cites || "- Curriculum Knowledge Base"}\n`;
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `workshop-card-${skillLevel.toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const bodyBadgeClass = (body?: string) => {
    switch (body) {
      case "BTEC":
        return "bg-blue-100 text-blue-800 border-blue-200";
      case "TEVTA":
        return "bg-emerald-100 text-emerald-800 border-emerald-200";
      case "NAVTTC":
        return "bg-amber-100 text-amber-800 border-amber-200";
      case "TEXTBOOK_UR":
        return "bg-purple-100 text-purple-800 border-purple-200";
      case "DIAGNOSTIC_CASE":
        return "bg-rose-100 text-rose-800 border-rose-200";
      case "WORKSHOP_UR":
        return "bg-fuchsia-100 text-fuchsia-800 border-fuchsia-200";
      default:
        return "bg-slate-100 text-slate-700 border-slate-200";
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4 sticky top-0 z-20 shadow-sm">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-600 text-white rounded-lg shadow-md">
              <Cpu className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-slate-900">
                Pedagogical Reasoning Agent
                <span className="text-xs bg-indigo-100 text-indigo-800 font-semibold px-2 py-0.5 rounded-full ml-2">
                  Purely Dynamic • Gemma 4 12B
                </span>
              </h1>
              <p className="text-xs text-slate-500">
                LlamaIndex Parent–Child (BTEC + TEVTA + NAVTTC) • BGE-M3 Hybrid + Reranker
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2 bg-slate-100 px-3 py-1.5 rounded-full text-xs font-medium text-slate-700">
              <span
                className={`w-2.5 h-2.5 rounded-full ${
                  status?.model_installed
                    ? "bg-emerald-500 animate-pulse"
                    : status
                    ? "bg-amber-500"
                    : "bg-red-500"
                }`}
              />
              {loadingStatus ? (
                <span>Checking Engine...</span>
              ) : status ? (
                <span>
                  {status.model} • {status.rag_document_count} leaves ({status.rag_parent_count || 0} sections)
                </span>
              ) : (
                <span>Engine Offline (Start backend)</span>
              )}
              <button onClick={checkStatus} className="hover:text-indigo-600 p-0.5 ml-1" title="Refresh Status">
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>

            <Link
              href="/"
              className="text-xs font-semibold text-slate-600 hover:text-slate-900 px-3 py-1.5 border border-slate-200 rounded-lg hover:bg-slate-50"
            >
              Back to Home
            </Link>
          </div>
        </div>
      </header>

      {/* Main Container */}
      <main className="max-w-7xl mx-auto p-6 flex-1 w-full grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column: Profile & Dynamic Controls (4 cols) */}
        <div className="lg:col-span-4 space-y-5">
          {/* Student Profile Card */}
          <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-600" />
                1. Student Profile (Module 1)
              </h2>
              <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded font-mono">
                Adaptive Context
              </span>
            </div>

            {/* Skill Level */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1.5">
                Cognitive Skill Level (Bloom&apos;s)
              </label>
              <div className="grid grid-cols-3 gap-1.5">
                {(["Beginner", "Intermediate", "Advanced"] as const).map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    onClick={() => setSkillLevel(lvl)}
                    className={`py-1.5 px-2 text-xs font-medium rounded-lg border transition-all ${
                      skillLevel === lvl
                        ? "bg-indigo-600 border-indigo-600 text-white shadow-sm"
                        : "bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            </div>

            {/* Curriculum Track Selector */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Curriculum Track Priority
              </label>
              <select
                value={courseTrack}
                onChange={(e) => setCourseTrack(e.target.value)}
                className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="auto">Unified (TEVTA + NAVTTC + BTEC)</option>
                <option value="tevta_3m">TEVTA 3-Month Auto Electrician</option>
                <option value="tevta_6m">TEVTA 6-Month Auto Electrician</option>
                <option value="tevta_1yr">TEVTA 1-Year Auto Electrician (OCR)</option>
                <option value="navttc_3m">NAVTTC 3-Month Junior Technician</option>
                <option value="navttc_6m">NAVTTC 6-Month Hi-Tech Automotive</option>
                <option value="btec_l2">Pearson BTEC Level 2 (Electrical Units)</option>
                <option value="btec_l3">Pearson BTEC Int. Level 3 (EFI/EMS)</option>
              </select>
            </div>

            {/* Language Selection */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1.5">
                Preferred Instructional Language
              </label>
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { id: "roman_urdu", label: "Roman Urdu" },
                  { id: "en", label: "English" },
                  { id: "ur", label: "Urdu (اردو)" },
                ].map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setPreferredLanguage(item.id as any)}
                    className={`py-1.5 px-2 text-xs font-medium rounded-lg border transition-all ${
                      preferredLanguage === item.id
                        ? "bg-indigo-600 border-indigo-600 text-white shadow-sm"
                        : "bg-slate-50 border-slate-200 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Identified Weaknesses (Reinforced Dynamically)
              </label>
              <input
                type="text"
                value={weaknesses}
                onChange={(e) => setWeaknesses(e.target.value)}
                className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Identified Strengths (Built Upon)
              </label>
              <input
                type="text"
                value={strengths}
                onChange={(e) => setStrengths(e.target.value)}
                className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>
          </div>

          {/* Dynamic Mode Selector Card */}
          <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm space-y-4">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
              <Wrench className="w-4 h-4 text-indigo-600" />
              2. Dynamic Tutoring Mode
            </h2>

            <div className="grid grid-cols-2 gap-2">
              {[
                { id: "interactive_lesson", title: "Interactive Lesson", desc: "Natural, adaptive teaching", Icon: BookOpen },
                { id: "guided_diagnosis", title: "Bench Diagnosis", desc: "Interactive fault checks", Icon: Wrench },
                { id: "concept_explanation", title: "Concept Explain", desc: "Clear intuition & analogy", Icon: HelpCircle },
                { id: "study_plan", title: "Study Roadmap", desc: "Curriculum-ordered plan", Icon: Calendar },
              ].map(({ id, title, desc, Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setMode(id as TutorMode)}
                  className={`p-2.5 text-left rounded-lg border text-xs transition-all ${
                    mode === id
                      ? "border-indigo-600 bg-indigo-50/60 text-indigo-950 font-semibold"
                      : "border-slate-200 hover:bg-slate-50 text-slate-700"
                  }`}
                >
                  <div className="font-bold flex items-center gap-1.5 mb-0.5">
                    <Icon className="w-3.5 h-3.5 text-indigo-600" />
                    {title}
                  </div>
                  <div className="text-[10px] text-slate-500 font-normal leading-tight">{desc}</div>
                </button>
              ))}
            </div>

            {mode === "interactive_lesson" || mode === "study_plan" ? (
              <div>
                <label className="text-xs font-semibold text-slate-700 block mb-1">
                  Topic or Learning Goal
                </label>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="e.g. Battery Voltage & Alternator Charging..."
                />
              </div>
            ) : (
              <div>
                <label className="text-xs font-semibold text-slate-700 block mb-1">
                  Workshop Problem or Question
                </label>
                <textarea
                  rows={3}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="Describe the symptom or ask in English, Urdu, or Roman Urdu..."
                />
              </div>
            )}

            <button
              type="button"
              disabled={isLoading}
              onClick={handleGenerate}
              className={`w-full py-2.5 px-4 rounded-lg font-medium text-xs text-white shadow flex items-center justify-center gap-2 transition-all ${
                isLoading
                  ? "bg-slate-400 cursor-not-allowed"
                  : "bg-indigo-600 hover:bg-indigo-700 active:scale-[0.99]"
              }`}
            >
              {isLoading ? (
                <>
                  <RefreshCw className="w-4 h-4 animate-spin" />
                  Reranking Evidence &amp; Reasoning with Gemma 4 12B...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  Generate Dynamic Tutoring Response
                </>
              )}
            </button>
          </div>

          {/* Interactive Follow-Up Box */}
          {resultText && !isLoading && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
              <div className="px-5 pt-4 pb-3 border-b border-slate-100 space-y-1">
                <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
                  <MessageCircle className="w-4 h-4 text-indigo-600" />
                  3. Interactive Follow-Up Dialogue
                </h2>
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  Report a multimeter reading or ask a follow-up question in English, Urdu, or Roman Urdu.
                </p>
              </div>

              <div ref={chatRef} className="h-64 overflow-y-auto px-4 py-3 space-y-3 bg-slate-50">
                {followUps.length === 0 && !isFollowUpLoading && (
                  <p className="text-[11px] text-slate-400 text-center py-8">
                    Ask a follow-up or report your workshop measurement below.
                  </p>
                )}
                {followUps.map((item, idx) => (
                  <div key={idx} className="space-y-2">
                    <div className="flex justify-end">
                      <div className="max-w-[90%] rounded-2xl rounded-br-md bg-indigo-600 text-white px-3 py-2">
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-indigo-100 mb-0.5">You</p>
                        <p className="text-xs leading-relaxed whitespace-pre-wrap">{item.question}</p>
                      </div>
                    </div>
                    <div className="flex justify-start">
                      <div className="max-w-[90%] rounded-2xl rounded-bl-md bg-white border border-slate-200 px-3 py-2">
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-indigo-600 mb-1">Ustaad (Gemma 4 12B)</p>
                        {item.pending ? (
                          <p className="text-xs text-slate-500 flex items-center gap-1.5">
                            <RefreshCw className="w-3 h-3 animate-spin" />
                            Thinking...
                          </p>
                        ) : (
                          <div className="prose prose-sm max-w-none text-slate-800 text-xs leading-relaxed">
                            <ReactMarkdown>{item.answer}</ReactMarkdown>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <div className="p-3 border-t border-slate-200 bg-white space-y-2">
                <textarea
                  rows={2}
                  value={followUpQuery}
                  onChange={(e) => setFollowUpQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      handleFollowUp();
                    }
                  }}
                  disabled={isFollowUpLoading}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-none"
                  placeholder="Type your follow-up or reading (e.g. 'Battery 12.1V dikha rahi hai')..."
                />
                <button
                  type="button"
                  disabled={isFollowUpLoading || !followUpQuery.trim()}
                  onClick={handleFollowUp}
                  className={`w-full py-2 px-4 rounded-lg font-medium text-xs text-white shadow flex items-center justify-center gap-2 transition-all ${
                    isFollowUpLoading || !followUpQuery.trim()
                      ? "bg-slate-400 cursor-not-allowed"
                      : "bg-slate-800 hover:bg-slate-900"
                  }`}
                >
                  <MessageCircle className="w-3.5 h-3.5" />
                  {isFollowUpLoading ? "Answering..." : "Send Follow-Up"}
                </button>
              </div>
            </div>
          )}

          {/* Zero-Leakage Architecture Callout */}
          <div className="p-4 bg-indigo-50 border border-indigo-100 rounded-xl text-xs space-y-1.5">
            <div className="font-bold text-indigo-900 flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-indigo-600" />
              LlamaIndex Shared Curriculum Index (Zero QA Leakage)
            </div>
            <p className="text-[11px] text-indigo-800 leading-relaxed">
              Indexed from filtered BTEC L2/L3 units, TEVTA 3M/6M/1-Yr (OCR), NAVTTC 3M/6M, and cleaned multilingual textbooks. QA datasets (01/02/03/07) are 100% held out for scientific evaluation &amp; quizzes.
            </p>
          </div>
        </div>

        {/* Right Column: Dynamic Response & Evidence Traceability (8 cols) */}
        <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col overflow-hidden">
          {/* Tabs */}
          <div className="border-b border-slate-200 px-6 pt-3 flex flex-wrap items-center gap-5 bg-slate-50/50">
            <button
              onClick={() => setActiveTab("content")}
              className={`pb-3 text-xs font-bold transition-all border-b-2 ${
                activeTab === "content"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              Dynamic Tutor Output
            </button>

            <button
              onClick={() => setActiveTab("sources")}
              className={`pb-3 text-xs font-bold transition-all border-b-2 flex items-center gap-1.5 ${
                activeTab === "sources"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              Reranked Evidence
              {sources.length > 0 && (
                <span className="bg-indigo-100 text-indigo-700 text-[10px] px-1.5 rounded-full font-mono">
                  {sources.length}
                </span>
              )}
            </button>

            <button
              onClick={() => setActiveTab("resources")}
              className={`pb-3 text-xs font-bold transition-all border-b-2 flex items-center gap-1.5 ${
                activeTab === "resources"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              Recommended Resources
              {resources.length > 0 && (
                <span className="bg-amber-100 text-amber-800 text-[10px] px-1.5 rounded-full font-mono">
                  {resources.length}
                </span>
              )}
            </button>

            {resultText && (
              <button
                onClick={handleLoadQuickQuiz}
                className={`pb-3 text-xs font-bold transition-all border-b-2 flex items-center gap-1.5 ${
                  activeTab === "quiz"
                    ? "border-indigo-600 text-indigo-600"
                    : "border-transparent text-slate-500 hover:text-slate-700"
                }`}
              >
                <ClipboardCheck className="w-3.5 h-3.5" />
                Check My Understanding
              </button>
            )}

            <div className="ml-auto pb-2.5 flex items-center gap-2">
              {classifiedIntent && (
                <span className="text-[10px] font-semibold px-2.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 capitalize">
                  {classifiedIntent.replace(/_/g, " ")}
                </span>
              )}
              {resultText && (
                <button
                  onClick={handleExportPocketCard}
                  className="text-[11px] font-medium px-2.5 py-1 rounded-md border border-slate-200 bg-white hover:bg-slate-100 text-slate-700 flex items-center gap-1"
                  title="Download offline workshop quick-reference card"
                >
                  <Download className="w-3 h-3" />
                  Pocket Card
                </button>
              )}
            </div>
          </div>

          {/* Tab Body */}
          <div ref={outputRef} className="p-6 flex-1 overflow-y-auto max-h-[760px]">
            {isLoading ? (
              <div className="h-96 flex flex-col items-center justify-center text-center space-y-3">
                <RefreshCw className="w-8 h-8 text-indigo-600 animate-spin" />
                <div className="font-semibold text-slate-700 text-sm">
                  Hybrid Retrieval → BGE-M3 Reranking → Gemma 4 12B Synthesis...
                </div>
                <div className="text-xs text-slate-400 max-w-md">
                  Merging BTEC, TEVTA, NAVTTC &amp; textbook evidence for {skillLevel} level in {preferredLanguage}.
                </div>
              </div>
            ) : resultText ? (
              activeTab === "content" ? (
                <div className="space-y-4">
                  {!evidenceSufficient && (
                    <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-amber-900 text-xs flex items-center gap-2">
                      <ShieldAlert className="w-4 h-4 shrink-0" />
                      <span>
                        Evidence confidence gate triggered (max rerank score:{" "}
                        {maxRerankScore !== null ? maxRerankScore.toFixed(2) : "0.00"}) — honest refusal returned to prevent hallucination.
                      </span>
                    </div>
                  )}
                  <div className="prose prose-sm max-w-none text-slate-800 space-y-3">
                    <ReactMarkdown>{resultText}</ReactMarkdown>
                  </div>
                </div>
              ) : activeTab === "sources" ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      BGE-M3 Reranked Curriculum Evidence
                    </h3>
                    {maxRerankScore !== null && (
                      <span className="text-[11px] font-mono text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded">
                        Top Relevance: {(maxRerankScore * 100).toFixed(1)}%
                      </span>
                    )}
                  </div>
                  {sources.length === 0 ? (
                    <p className="text-xs text-slate-400">No grounded curriculum passages exceeded the relevance gate.</p>
                  ) : (
                    <div className="space-y-3">
                      {sources.map((s, idx) => (
                        <div key={idx} className="p-4 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-2">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="bg-indigo-600 text-white text-[10px] px-1.5 py-0.5 rounded font-mono">
                              #{idx + 1}
                            </span>
                            <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${bodyBadgeClass(s.curriculum_body)}`}>
                              {s.curriculum_body || "Reference"}
                            </span>
                            <span className="font-semibold text-slate-900">{s.citation || s.source}</span>
                            {s.merged_from_parent && (
                              <span className="text-[10px] bg-teal-100 text-teal-800 px-1.5 py-0.5 rounded font-medium">
                                Auto-Merged Parent
                              </span>
                            )}
                            {typeof s.rerank_score === "number" && (
                              <span className="ml-auto text-[10px] font-mono bg-white border border-slate-200 px-2 py-0.5 rounded text-slate-700">
                                Rerank: {(s.rerank_score * 100).toFixed(1)}%
                              </span>
                            )}
                          </div>
                          <div className="text-slate-700 text-[11px] font-medium">{s.topic}</div>
                          {s.snippet && (
                            <p className="text-[11px] text-slate-500 leading-relaxed italic">
                              &ldquo;{s.snippet}...&rdquo;
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : activeTab === "resources" ? (
                <div className="space-y-4">
                  <div>
                    <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      Recommended Resources (Local-First Catalogue + Web)
                    </h3>
                    <p className="text-xs text-slate-500 mt-1">
                      Each resource shows its provenance (catalogue, curriculum transcripts, cache, Wikipedia, YouTube, or DDGS),
                      retrieval time, and live link verification latency.
                    </p>
                  </div>
                  <AgentResourcePanel resources={resources} />
                </div>
              ) : (
                <div className="space-y-4">
                  <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                    Bloom Self-Check Quiz (Held-Out QA Bank — {skillLevel})
                  </h3>
                  {loadingQuiz ? (
                    <p className="text-xs text-slate-500 flex items-center gap-2">
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Loading held-out Bloom questions...
                    </p>
                  ) : quizItems.length === 0 ? (
                    <p className="text-xs text-slate-400">No matching Bloom quiz items found for this topic.</p>
                  ) : (
                    <div className="space-y-3">
                      {quizItems.map((q, idx) => (
                        <div key={idx} className="p-4 bg-slate-50 border border-slate-200 rounded-lg space-y-2">
                          <div className="flex items-center gap-2 text-[10px] font-semibold uppercase">
                            <span className="bg-indigo-100 text-indigo-800 px-2 py-0.5 rounded">Q{idx + 1}</span>
                            <span className="bg-slate-200 text-slate-700 px-2 py-0.5 rounded">{q.difficulty}</span>
                            <span className="bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded">{q.knowledge_dimension}</span>
                          </div>
                          <p className="text-xs font-semibold text-slate-900">{q.question}</p>
                          <button
                            type="button"
                            onClick={() => setRevealedQuiz((prev) => ({ ...prev, [idx]: !prev[idx] }))}
                            className="text-[11px] font-semibold text-indigo-600 hover:underline"
                          >
                            {revealedQuiz[idx] ? "Hide Model Answer" : "Reveal Model Answer"}
                          </button>
                          {revealedQuiz[idx] && (
                            <p className="text-xs text-slate-700 bg-white p-3 rounded border border-slate-200">
                              {q.answer}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )
            ) : (
              <div className="h-96 flex flex-col items-center justify-center text-center space-y-3 text-slate-400">
                <BookOpen className="w-12 h-12 stroke-[1.5] text-slate-300" />
                <div className="text-sm font-semibold text-slate-600">
                  Ready for Purely Dynamic Pedagogical Tutoring
                </div>
                <p className="text-xs max-w-md">
                  Choose a curriculum track, skill level, and tutoring mode on the left. Evidence is retrieved across BTEC, TEVTA, NAVTTC &amp; textbooks, reranked with BGE-M3, and synthesized naturally by local Gemma 4 12B.
                </p>
              </div>
            )}
          </div>

          {/* Footer Telemetry */}
          <div className="border-t border-slate-100 bg-slate-50 px-6 py-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              <span>
                {status?.model || "gemma4:12b-it-qat"} • BGE-M3 Hybrid + Reranker • Purely Dynamic Pedagogy
              </span>
            </div>
            <div>
              {telemetry?.tokens_per_sec ? (
                <span className="font-mono">
                  {telemetry.generated_tokens} tok • {telemetry.tokens_per_sec} tok/s • {(telemetry.total_ms / 1000).toFixed(1)}s
                </span>
              ) : (
                <span>Zero QA Leakage • Held-Out Eval Verified</span>
              )}
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
