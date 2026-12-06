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
  ArrowRight,
  ExternalLink,
  RefreshCw,
  HelpCircle,
  MessageCircle,
  Clock
} from "lucide-react";
import { getBackendBaseUrl } from "@/lib/backendUrl";

interface AgentStatus {
  status: string;
  model: string;
  rag_document_count: number;
  rag_collection: string;
}

interface RetrievedSource {
  source: string;
  topic: string;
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
          <h4 className="text-xs font-bold text-slate-900">Resource Agent</h4>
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

  // Student Profile Inputs (Simulating Module 1 handoff)
  const [skillLevel, setSkillLevel] = useState<"Beginner" | "Intermediate" | "Advanced">("Beginner");
  const [preferredLanguage, setPreferredLanguage] = useState<"roman_urdu" | "en" | "ur">("roman_urdu");
  const [weaknesses, setWeaknesses] = useState("Multimeter settings, Voltage drop testing");
  const [strengths, setStrengths] = useState("Basic safety, Tool identification");

  // Interaction State
  const [mode, setMode] = useState<"lesson" | "explain">("lesson");
  const [topic, setTopic] = useState("Testing Car Battery Voltage and State of Charge");
  const [query, setQuery] = useState("Starter motor sirf click karta hai lekin engine crank nahi hota. Multimeter se kaise troubleshoot karein?");
  
  const [isLoading, setIsLoading] = useState(false);
  const [isFollowUpLoading, setIsFollowUpLoading] = useState(false);
  const [resultText, setResultText] = useState<string | null>(null);
  const [followUps, setFollowUps] = useState<FollowUpItem[]>([]);
  const [followUpQuery, setFollowUpQuery] = useState("");
  const [sources, setSources] = useState<RetrievedSource[]>([]);
  const [resourcesTavily, setResourcesTavily] = useState<RecommendedResource[]>([]);
  const [resourcesQwen, setResourcesQwen] = useState<RecommendedResource[]>([]);
  const [latencyTavily, setLatencyTavily] = useState<number | null>(null);
  const [latencyQwen, setLatencyQwen] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<"content" | "sources" | "resources">("content");
  const outputRef = useRef<HTMLDivElement>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chatRef.current) return;
    chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [followUps, isFollowUpLoading]);

  const API_BASE = getBackendBaseUrl();

  // Fetch backend agent status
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
    weaknesses: weaknesses.split(",").map(w => w.trim()).filter(Boolean),
    strengths: strengths.split(",").map(s => s.trim()).filter(Boolean)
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
    return parts.join("\n\n").slice(-2500);
  };

  // First lesson plan / diagnostic Q&A — always fetches resources
  const handleGenerate = async () => {
    setIsLoading(true);
    setResultText(null);
    setFollowUps([]);
    setFollowUpQuery("");
    setSources([]);
    setResourcesTavily([]);
    setResourcesQwen([]);
    setLatencyTavily(null);
    setLatencyQwen(null);
    setActiveTab("content");

    const profile = studentProfile();

    try {
      if (mode === "lesson") {
        const res = await fetch(`${API_BASE}/api/pedagogical/lesson-plan`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ topic, student_profile: profile })
        });
        const data = await res.json();
        if (data.lesson_plan) {
          setResultText(data.lesson_plan);
          setSources(data.retrieved_sources || []);
          applyResourceComparison(data, true);
        } else {
          setResultText("Error generating lesson plan: " + (data.error || "Unknown error"));
        }
      } else {
        const res = await fetch(`${API_BASE}/api/pedagogical/explain`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ query, student_profile: profile, is_follow_up: false })
        });
        const data = await res.json();
        if (data.response) {
          setResultText(data.response);
          setSources(data.retrieved_sources || []);
          applyResourceComparison(data, true);
        } else {
          setResultText("Error generating explanation: " + (data.error || "Unknown error"));
        }
      }
    } catch (err: any) {
      setResultText("Network error: " + err.message);
    } finally {
      setIsLoading(false);
    }
  };

  // Follow-up Q&A — skips resources unless the student asks for videos/articles/links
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
          topic: mode === "lesson" ? topic : query,
          student_profile: studentProfile(),
          is_follow_up: true,
          prior_context: prior,
        })
      });
      const data = await res.json();
      const answer = String(data.response || data.lesson_plan || "").trim();
      setFollowUps((prev) =>
        prev.map((item) =>
          item.pending && item.question === question
            ? {
                question,
                answer: answer || ("Error answering follow-up: " + (data.error || "Empty tutor response")),
                pending: false,
              }
            : item
        )
      );
      if (data.retrieved_sources?.length) {
        setSources(data.retrieved_sources);
      }
      applyResourceComparison(data, false);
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

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col">
      {/* Top Header */}
      <header className="bg-white border-b border-slate-200 px-6 py-4 sticky top-0 z-20 shadow-sm">
        <div className="max-w-7xl mx-auto flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-indigo-600 text-white rounded-lg shadow-md">
              <Cpu className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-slate-900">
                Pedagogical Reasoning Agent <span className="text-xs bg-indigo-100 text-indigo-800 font-semibold px-2 py-0.5 rounded-full ml-2">Module 2</span>
              </h1>
              <p className="text-xs text-slate-500">
                FYP Prototype Demo — Muhammad Abdullah Waqar
              </p>
            </div>
          </div>

          <div className="flex items-center gap-4">
            {/* Status pill */}
            <div className="flex items-center gap-2 bg-slate-100 px-3 py-1.5 rounded-full text-xs font-medium text-slate-700">
              <span className={`w-2.5 h-2.5 rounded-full ${status ? "bg-emerald-500 animate-pulse" : "bg-red-500"}`} />
              {loadingStatus ? (
                <span>Checking Engine...</span>
              ) : status ? (
                <span>
                  {status.model} • RAG: {status.rag_document_count} chunks (BTEC + NAVTTC)
                </span>
              ) : (
                <span>Engine Offline (Start backend)</span>
              )}
              <button 
                onClick={checkStatus} 
                className="hover:text-indigo-600 p-0.5 ml-1"
                title="Refresh Status"
              >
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
        
        {/* Left Column: Student Profile & Request Controls (4 cols) */}
        <div className="lg:col-span-4 space-y-6">
          
          {/* Module 1 Context Handoff Card */}
          <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
                <Layers className="w-4 h-4 text-indigo-600" />
                1. Student Profile (Module 1)
              </h2>
              <span className="text-[10px] bg-slate-100 text-slate-600 px-2 py-0.5 rounded font-mono">
                Simulated Handoff
              </span>
            </div>

            {/* Skill Level Selection */}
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

            {/* Language Selection */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1.5">
                Preferred Instructional Language
              </label>
              <div className="grid grid-cols-3 gap-1.5">
                {[
                  { id: "roman_urdu", label: "Roman Urdu" },
                  { id: "en", label: "English" },
                  { id: "ur", label: "Urdu (اردو)" }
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
              <p className="text-[11px] text-slate-500 mt-1">
                {preferredLanguage === "roman_urdu"
                  ? "Code-switched Urdu in Latin script with English automotive terms."
                  : preferredLanguage === "en"
                  ? "Formal automotive technical English."
                  : "Standard Urdu script (اردو)."}
              </p>
            </div>

            {/* Weaknesses */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Identified Weaknesses (To address)
              </label>
              <input
                type="text"
                value={weaknesses}
                onChange={(e) => setWeaknesses(e.target.value)}
                className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                placeholder="e.g. Multimeter settings, Voltage drop"
              />
            </div>

            {/* Strengths */}
            <div>
              <label className="text-xs font-semibold text-slate-700 block mb-1">
                Identified Strengths (To build upon)
              </label>
              <input
                type="text"
                value={strengths}
                onChange={(e) => setStrengths(e.target.value)}
                className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                placeholder="e.g. Safety, Tool identification"
              />
            </div>
          </div>

          {/* Action / Intent Selection Card */}
          <div className="bg-white rounded-xl p-5 border border-slate-200 shadow-sm space-y-4">
            <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
              <Wrench className="w-4 h-4 text-indigo-600" />
              2. Pedagogical Action
            </h2>

            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setMode("lesson")}
                className={`p-3 text-left rounded-lg border text-xs transition-all ${
                  mode === "lesson"
                    ? "border-indigo-600 bg-indigo-50/50 text-indigo-950 font-semibold"
                    : "border-slate-200 hover:bg-slate-50 text-slate-700"
                }`}
              >
                <div className="font-bold flex items-center gap-1.5 mb-1">
                  <BookOpen className="w-3.5 h-3.5 text-indigo-600" />
                  9-Section Lesson
                </div>
                <div className="text-[11px] text-slate-500 font-normal leading-tight">
                  Generates full curriculum lesson with practical steps & self-check.
                </div>
              </button>

              <button
                type="button"
                onClick={() => setMode("explain")}
                className={`p-3 text-left rounded-lg border text-xs transition-all ${
                  mode === "explain"
                    ? "border-indigo-600 bg-indigo-50/50 text-indigo-950 font-semibold"
                    : "border-slate-200 hover:bg-slate-50 text-slate-700"
                }`}
              >
                <div className="font-bold flex items-center gap-1.5 mb-1">
                  <HelpCircle className="w-3.5 h-3.5 text-indigo-600" />
                  Diagnostic Q&A
                </div>
                <div className="text-[11px] text-slate-500 font-normal leading-tight">
                  Step-by-step automotive fault isolation grounded in RAG.
                </div>
              </button>
            </div>

            {/* Input Prompt */}
            {mode === "lesson" ? (
              <div>
                <label className="text-xs font-semibold text-slate-700 block mb-1">
                  Lesson Topic (Curriculum Target)
                </label>
                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="Enter vocational topic..."
                />
              </div>
            ) : (
              <div>
                <label className="text-xs font-semibold text-slate-700 block mb-1">
                  Student Workshop Query
                </label>
                <textarea
                  rows={3}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="w-full text-xs p-2.5 bg-slate-50 border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  placeholder="Ask a technical or diagnostic question..."
                />
              </div>
            )}

            {/* Trigger Button */}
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
                  Reasoning with Gemma 4 E2B + RAG...
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4" />
                  {mode === "lesson" ? "Generate 9-Section Lesson Plan" : "Explain & Troubleshoot"}
                </>
              )}
            </button>
          </div>

          {resultText && !isLoading && (
            <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-hidden flex flex-col">
              <div className="px-5 pt-4 pb-3 border-b border-slate-100 space-y-1">
                <h2 className="text-sm font-bold uppercase tracking-wider text-slate-500 flex items-center gap-2">
                  <MessageCircle className="w-4 h-4 text-indigo-600" />
                  3. Follow-up Q&amp;A
                </h2>
                <p className="text-[11px] text-slate-500 leading-relaxed">
                  Chat stays in this box. Resources stay from the first turn unless you ask for videos, articles, or links.
                </p>
              </div>

              <div
                ref={chatRef}
                className="h-72 overflow-y-auto overscroll-contain px-4 py-3 space-y-3 bg-slate-50"
              >
                {followUps.length === 0 && !isFollowUpLoading && (
                  <p className="text-[11px] text-slate-400 text-center py-10">
                    Ask a follow-up below. The answer will appear in this dialogue.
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
                        <p className="text-[10px] font-semibold uppercase tracking-wider text-indigo-600 mb-1">Tutor</p>
                        {item.pending ? (
                          <p className="text-xs text-slate-500 flex items-center gap-1.5">
                            <RefreshCw className="w-3 h-3 animate-spin" />
                            Generating answer...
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
                  placeholder="Type a follow-up question..."
                />
                <button
                  type="button"
                  disabled={isFollowUpLoading || !followUpQuery.trim()}
                  onClick={handleFollowUp}
                  className={`w-full py-2 px-4 rounded-lg font-medium text-xs text-white shadow flex items-center justify-center gap-2 transition-all ${
                    isFollowUpLoading || !followUpQuery.trim()
                      ? "bg-slate-400 cursor-not-allowed"
                      : "bg-slate-800 hover:bg-slate-900 active:scale-[0.99]"
                  }`}
                >
                  {isFollowUpLoading ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      Answering...
                    </>
                  ) : (
                    <>
                      <MessageCircle className="w-3.5 h-3.5" />
                      Send
                    </>
                  )}
                </button>
              </div>
            </div>
          )}

          {/* Architecture Callout */}
          <div className="p-4 bg-indigo-50 border border-indigo-100 rounded-xl text-xs space-y-2">
            <div className="font-bold text-indigo-900 flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-indigo-600" />
              Unified Knowledge Base Active
            </div>
            <p className="text-[11px] text-indigo-800 leading-relaxed">
              Grounds outputs using BTEC Level 1/2 &amp; 3 Vehicle Technology specifications and curated NAVTTC datasets (1,898+ vectors indexed).
            </p>
          </div>

        </div>

        {/* Right Column: Output Viewer & Traceability (8 cols) */}
        <div className="lg:col-span-8 bg-white rounded-xl border border-slate-200 shadow-sm flex flex-col overflow-hidden">
          
          {/* Tabs */}
          <div className="border-b border-slate-200 px-6 pt-3 flex items-center gap-6 bg-slate-50/50">
            <button
              onClick={() => setActiveTab("content")}
              className={`pb-3 text-xs font-bold transition-all border-b-2 ${
                activeTab === "content"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              Generated Pedagogical Output
            </button>

            <button
              onClick={() => setActiveTab("sources")}
              className={`pb-3 text-xs font-bold transition-all border-b-2 flex items-center gap-1.5 ${
                activeTab === "sources"
                  ? "border-indigo-600 text-indigo-600"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              Retrieved Sources (RAG)
              {sources.length > 0 && (
                <span className="bg-indigo-100 text-indigo-700 text-[10px] px-1.5 py-0.2 rounded-full font-mono">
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
              {(resourcesTavily.length + resourcesQwen.length) > 0 && (
                <span className="bg-amber-100 text-amber-800 text-[10px] px-1.5 py-0.2 rounded-full font-mono">
                  {resourcesTavily.length + resourcesQwen.length}
                </span>
              )}
            </button>
          </div>

          {/* Tab Content Body */}
          <div ref={outputRef} className="p-6 flex-1 overflow-y-auto max-h-[750px]">
            {isLoading ? (
              <div className="h-96 flex flex-col items-center justify-center text-center space-y-3">
                <RefreshCw className="w-8 h-8 text-indigo-600 animate-spin" />
                <div className="font-semibold text-slate-700 text-sm">
                  Pedagogical Agent is synthesizing content...
                </div>
                <div className="text-xs text-slate-400 max-w-sm">
                  Retrieving BTEC curriculum passages, aligning with Bloom&apos;s level ({skillLevel}), and formatting in {preferredLanguage}.
                </div>
              </div>
            ) : resultText ? (
              activeTab === "content" ? (
                <div className="prose prose-sm max-w-none text-slate-800 space-y-4">
                  <ReactMarkdown>{resultText}</ReactMarkdown>
                </div>
              ) : activeTab === "sources" ? (
                <div className="space-y-4">
                  <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                    Grounded Knowledge Passages Used by Gemma
                  </h3>
                  {sources.length === 0 ? (
                    <p className="text-xs text-slate-400">No sources retrieved.</p>
                  ) : (
                    <div className="space-y-3">
                      {sources.map((s, idx) => (
                        <div key={idx} className="p-3.5 bg-slate-50 border border-slate-200 rounded-lg text-xs space-y-1">
                          <div className="font-bold text-indigo-900 flex items-center gap-2">
                            <span className="bg-indigo-600 text-white text-[10px] px-1.5 py-0.5 rounded">
                              Source {idx + 1}
                            </span>
                            {s.source}
                          </div>
                          <div className="text-slate-600 text-[11px]">
                            <span className="font-medium text-slate-700">Topic:</span> {s.topic}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="space-y-4">
                  <div>
                    <h3 className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                      Recommended resources
                    </h3>
                    <p className="text-xs text-slate-500 mt-1">
                      Each resource shows where it came from (catalogue, cache, Tavily, Wikipedia, YouTube or a search engine),
                      how long finding it took, and how long opening its link took.
                    </p>
                  </div>
                  <AgentResourcePanel resources={[...resourcesTavily, ...resourcesQwen]} />
                </div>
              )
            ) : (
              <div className="h-96 flex flex-col items-center justify-center text-center space-y-3 text-slate-400">
                <BookOpen className="w-12 h-12 stroke-[1.5] text-slate-300" />
                <div className="text-sm font-semibold text-slate-600">
                  Ready to test your Pedagogical Agent
                </div>
                <p className="text-xs max-w-sm">
                  Select a student profile on the left and click &quot;Generate 9-Section Lesson Plan&quot; to inspect real-time personalized instruction.
                </p>
              </div>
            )}
          </div>

          {/* Bottom Footer */}
          <div className="border-t border-slate-100 bg-slate-50 px-6 py-3 flex items-center justify-between text-[11px] text-slate-500">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              <span>Gemma 4 E2B • Bloom&apos;s Personalization • Roman Urdu Support</span>
            </div>
            <div>
              <span>FYP Supervisor Demo Ready</span>
            </div>
          </div>

        </div>

      </main>
    </div>
  );
}
