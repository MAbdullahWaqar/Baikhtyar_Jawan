"use client";

import Image from "next/image";
import { useRouter } from "next/navigation";
import chatbotIcon from "@/app/images/chatbot.png";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { isUrdu, normalizeLanguage, type UILanguage } from "@/lib/uiLanguage";
import { TutorMarkdown } from "@/components/TutorMarkdown";
import { ExternalLink, FileText, Newspaper, PlayCircle } from "lucide-react";
import { SpeakButton } from "@/components/SpeakButton";
import { TranslationRetry } from "@/components/TranslationRetry";
import { learnerFetch } from "@/lib/backendUrl";

type SessionRow = {
  dateKey: string;
  preview: string;
  messageCount: number;
};

type ChatMsg = {
  role: string;
  content: string;
  at?: string;
  turnId?: string;
  sourceLanguage?: UILanguage;
  replyLanguage?: UILanguage;
  translationPending?: boolean;
  resources?: {
    title: string;
    url: string;
    type: string;
    source?: string;
    origin?: string;
    retrieval_ms?: number;
    link_status?: string;
  }[];
  contextStatus?: { memory?: string; resources?: string };
};

const RESOURCE_ORIGIN: Record<string, string> = {
  catalogue: "Catalogue",
  curriculum_index: "Curriculum library",
  web_cache: "Saved result",
  tavily: "Web",
  wikipedia: "Wikipedia",
  youtube: "YouTube",
  ddgs: "Web",
  searxng: "Web",
};

function resourceTime(ms?: number): string | null {
  if (typeof ms !== "number") return null;
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;
}

function localDateKey(): string {
  const d = new Date();
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

export default function SparkyView() {
  const router = useRouter();
  const { user, isLoading } = useAuth();
  const urdu = isUrdu((user as { preferredLanguage?: string } | null)?.preferredLanguage);
  const token = user?.sessionToken;

  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [selectedDateKey, setSelectedDateKey] = useState(localDateKey);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [sending, setSending] = useState(false);
  const [translating, setTranslating] = useState<string | null>(null);
  const [sendError, setSendError] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const retryTurn = useRef<{ id: string; dateKey: string; text: string } | null>(null);
  const busy = sending || translating !== null;

  useEffect(() => {
    if (!isLoading && !token) {
      router.replace("/login?returnTo=%2Ftutor%3Fview%3Dchat");
    }
  }, [isLoading, token, router]);

  const loadSessions = useCallback(async () => {
    if (!token) return;
    setLoadingSessions(true);
    try {
      const res = await learnerFetch("/api/sparky/sessions", { sessionToken: token });
      if (res.status === 401) router.replace("/login?returnTo=%2Ftutor%3Fview%3Dchat");
      const data = await res.json().catch(() => ({}));
      setSessions(Array.isArray(data.sessions) ? data.sessions : []);
    } catch {
      setSessions([]);
    } finally {
      setLoadingSessions(false);
    }
  }, [token, router]);

  const loadMessagesForDay = useCallback(
    async (dateKey: string, signal: AbortSignal) => {
      if (!token) return;
      const qs = new URLSearchParams({ dateKey });
      try {
        const res = await learnerFetch(`/api/sparky/session?${qs}`, { sessionToken: token }, { signal });
        if (res.status === 401) router.replace("/login?returnTo=%2Ftutor%3Fview%3Dchat");
        const data = await res.json().catch(() => ({}));
        if (!signal.aborted) setMessages(Array.isArray(data.messages) ? data.messages : []);
      } catch {
        if (!signal.aborted) setMessages([]);
      }
    },
    [token, router]
  );

  useEffect(() => {
    if (token) void loadSessions();
  }, [token, loadSessions]);

  useEffect(() => {
    const controller = new AbortController();
    if (token && selectedDateKey) void loadMessagesForDay(selectedDateKey, controller.signal);
    return () => controller.abort();
  }, [token, selectedDateKey, loadMessagesForDay]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  const send = async () => {
    const text = input.trim();
    if (!text || busy || !token) return;
    const previous = retryTurn.current;
    const turn = previous?.text === text && previous.dateKey === selectedDateKey
      ? previous : { id: crypto.randomUUID(), dateKey: selectedDateKey, text };
    retryTurn.current = turn;
    setSending(true);
    setSendError("");
    try {
      const res = await learnerFetch("/api/sparky/chat", { sessionToken: token }, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          dateKey: selectedDateKey,
          turnId: turn.id,
        }),
      });
      if (res.status === 401) {
        router.replace("/login?returnTo=%2Ftutor%3Fview%3Dchat");
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error((data as { error?: string }).error || "Request failed.");
      const next = Array.isArray(data.messages) ? data.messages : [];
      setMessages(next);
      setInput("");
      retryTurn.current = null;
      await loadSessions();
    } catch (error) {
      setSendError(urdu ? "پیغام مکمل نہیں ہوا۔ دوبارہ بھیجیں۔" :
        error instanceof Error ? error.message : "The message could not be sent. Try again.");
    } finally {
      setSending(false);
    }
  };

  const retryTranslation = async (turnId?: string) => {
    if (!turnId || busy || !token) return;
    setTranslating(turnId);
    try {
      const res = await learnerFetch(`/api/sparky/chat/${encodeURIComponent(turnId)}/localize`,
        { sessionToken: token }, { method: "POST" });
      if (res.status === 401) {
        router.replace("/login?returnTo=%2Ftutor%3Fview%3Dchat");
        return;
      }
      const data = await res.json();
      if (res.ok && Array.isArray(data.messages)) setMessages(data.messages);
    } catch {
      // The pending reply remains visible and can be retried.
    } finally {
      setTranslating(null);
    }
  };

  if (isLoading) {
    return (
      <div
        className="min-h-[60vh] flex flex-col text-gray-800"
      >
        <div className="flex flex-1 items-center justify-center">
          <div className="text-lg text-gray-700">{urdu ? "لوڈ ہو رہا ہے…" : "Loading…"}</div>
        </div>
      </div>
    );
  }

  if (!token) return null;

  const todayKey = localDateKey();

  return (
    <div
      className={`text-gray-900 ${urdu ? "urdu-text" : ""}`}
    >
      <main className="mx-auto flex max-w-6xl flex-col gap-6 px-4 py-8 sm:px-6 lg:flex-row lg:gap-8">
        <aside className="w-full shrink-0 lg:max-w-sm">
          <div className="rounded-2xl border border-[#d6d3d1]/45 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center justify-between gap-3">
              <h2 className="text-xl font-bold text-gray-900 md:text-2xl">{urdu ? "چیٹ تاریخ" : "Chat history"}</h2>
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  setSelectedDateKey(todayKey);
                  void loadSessions();
                }}
                className="rounded-lg bg-[#174d37] px-3 py-2 text-sm font-bold text-white transition hover:opacity-95"
              >
                {urdu ? "آج" : "Today"}
              </button>
            </div>
            <p className="mb-4 text-sm leading-relaxed text-gray-700 md:text-base">
              {urdu
                ? "ہر کیلینڈر دن الگ سیشن۔ پرانے دن منتخب کریں یا آج کی بات چیت جاری رکھیں۔"
                : "Each calendar day is its own chat. Pick a past day or continue today\u2019s conversation."}
            </p>
            <div className="max-h-72 space-y-2 overflow-y-auto lg:max-h-[70vh]">
              {loadingSessions ? (
                <div className="animate-pulse space-y-2">
                  {[1, 2, 3].map((i) => (
                    <div key={i} className="h-12 rounded-xl bg-[#e7e5e4]" />
                  ))}
                </div>
              ) : sessions.length === 0 ? (
                <p className="text-base text-gray-600 md:text-lg">{urdu ? "ابھی تک کوئی سیشن نہیں" : "No sessions yet"}</p>
              ) : (
                sessions.map((s) => (
                  <button
                    key={s.dateKey}
                    type="button"
                    disabled={busy}
                    onClick={() => setSelectedDateKey(s.dateKey)}
                    className={`flex w-full flex-col rounded-xl border px-3 py-3 text-left transition md:px-4 md:py-3.5 ${
                      s.dateKey === selectedDateKey
                        ? "border-[#174d37] bg-[#f5f5f4] shadow-sm"
                        : "border-[#d6d3d1]/40 bg-white hover:border-[#174d37]/50"
                    }`}
                  >
                    <span className="text-sm font-bold text-gray-900 md:text-base">{s.dateKey}</span>
                    <span className="mt-0.5 truncate text-sm text-gray-600 md:text-base">
                      {s.preview || `(${s.messageCount} messages)`}
                    </span>
                  </button>
                ))
              )}
            </div>
          </div>
        </aside>

        <section className="flex min-h-[70vh] flex-1 flex-col overflow-hidden rounded-2xl border border-[#d6d3d1]/45 bg-white shadow-sm">
          <header
            className="relative border-b border-[#d6d3d1]/35 px-5 py-4 text-white sm:px-7 sm:py-5"
            style={{ backgroundColor: "#174d37" }}
          >
            <div className="max-w-[calc(100%-7.5rem)] sm:max-w-[calc(100%-9rem)]">
              <div className={`flex flex-row items-center gap-3 sm:gap-4 ${urdu ? 'flex-row-reverse' : ''}`} dir="ltr">
                <Image
                  src={chatbotIcon}
                  alt={urdu ? "اسپارکی" : "Sparky"}
                  width={48}
                  height={48}
                  className="h-10 w-10 shrink-0 object-contain md:h-11 md:w-11 lg:h-12 lg:w-12"
                  priority
                />
                <div className="min-w-0 flex-1">
                  <h1 className="text-2xl font-bold tracking-tight md:text-3xl lg:text-4xl">
                    {urdu ? "اسپارکی" : "Sparky"}
                  </h1>
                  <p className="mt-1 text-base text-white/95 md:text-lg">
                    {urdu ? "ورچوئل آٹو الیکٹریشن انسٹرکٹر" : "Virtual auto electrician instructor"}
                  </p>
                </div>
              </div>
            </div>
            <div className={`absolute top-4 sm:top-5 ${urdu ? "left-5 sm:left-7" : "right-5 sm:right-7"}`}>
              <span className="block text-left text-lg font-semibold tabular-nums text-white md:text-xl">
                {selectedDateKey}
              </span>
            </div>
          </header>

          <div ref={scrollRef} className="flex-1 space-y-5 overflow-y-auto bg-[#f5f5f4]/50 px-4 py-5 sm:px-7 sm:py-6">
            {messages.length === 0 ? (
              <div className="rounded-2xl border border-[#d6d3d1]/35 bg-white p-6 text-base leading-relaxed text-gray-800 md:p-8 md:text-lg">
                {urdu ? (
                  <>
                    <p className="mb-3 text-lg font-bold text-gray-900 md:text-xl">السلام علیکم</p>
                    <p>
                      آٹو الیکٹریکل نظام، فالٹ ٹربل شوٹنگ، یا حفاظتی مشورہ — اپنا سوال درج کریں۔
                    </p>
                  </>
                ) : (
                  <>
                    <p className="mb-3 text-lg font-bold text-gray-900 md:text-xl">Hey there !</p>
                    <p>
                      Ask anything about automotive electrics diagnostics, tools, circuits, safety. Messages for this
                      calendar day stay in this chat.
                    </p>
                  </>
                )}
              </div>
            ) : null}
            {messages.map((m, idx) => {
              const mine = (m.role || "").toLowerCase() === "user";
              const language = normalizeLanguage((mine ? m.sourceLanguage : m.replyLanguage) ?? user?.preferredLanguage);
              const urduMessage = language === "urdu";
              return (
                <div
                  key={`${idx}-${m.at ?? ""}-${m.role}`}
                  className={`flex ${mine ? "justify-end" : "justify-start"}`}
                >
                  <div
                    dir={mine ? "auto" : urduMessage ? "rtl" : "ltr"}
                    className={`max-w-[92%] rounded-2xl border px-4 py-3 leading-relaxed sm:max-w-[85%] md:px-5 md:py-4 ${urduMessage ? "urdu-text" : ""} ${
                      mine
                        ? "border-[#44403c] bg-[#174d37] text-white md:text-lg"
                        : "border-[#d6d3d1]/45 bg-white text-gray-900 tutor-prose max-w-none md:text-lg"
                    }`}
                  >
                    {language === "english" && !m.translationPending ? (
                      <div className={`mb-2 flex ${mine ? "justify-start" : "justify-end"}`}>
                        <SpeakButton
                          text={m.content}
                          lang="en-US"
                          variant={mine ? "onPrimary" : "default"}
                          className="!h-9 !w-9"
                          label="Listen"
                        />
                      </div>
                    ) : null}
                    {m.translationPending ? (
                      <TranslationRetry language={language} busy={translating === m.turnId} disabled={busy}
                        onRetry={() => void retryTranslation(m.turnId)} />
                    ) : !mine ? (
                      <>
                        <TutorMarkdown>{m.content}</TutorMarkdown>
                        {m.resources && m.resources.length > 0 && (
                          <section
                            aria-label={urduMessage ? "تجویز کردہ وسائل" : language === "roman_urdu" ?
                              "Tajweez karda zarae" : "Recommended resources"}
                            className="mt-4 space-y-2"
                          >
                            <p className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                              {urduMessage ? "تجویز کردہ وسائل" : language === "roman_urdu" ?
                                "Tajweez karda zarae" : "Recommended resources"}
                            </p>
                            {m.resources.map((resource) => {
                              const kind = (resource.type || "").toLowerCase();
                              const Icon = kind === "video" ? PlayCircle : kind === "pdf" ? FileText : Newspaper;
                              const origin = resource.origin ? RESOURCE_ORIGIN[resource.origin] : undefined;
                              const time = resourceTime(resource.retrieval_ms);
                              return (
                                <a
                                  key={resource.url}
                                  href={resource.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  dir="ltr"
                                  className="group flex items-start gap-3 rounded-xl border border-stone-200 bg-stone-50 p-3 no-underline transition hover:border-[#55a07a] hover:bg-white"
                                >
                                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white text-[#174d37] shadow-sm">
                                    <Icon className="h-4 w-4" />
                                  </span>
                                  <span className="min-w-0 flex-1">
                                    <span className="block break-words text-sm font-semibold leading-snug text-stone-900">
                                      {resource.title}
                                    </span>
                                    <span className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-stone-500">
                                      <span className="rounded bg-stone-900 px-1.5 py-0.5 font-bold uppercase tracking-wide text-white">
                                        {resource.type}
                                      </span>
                                      {resource.source ? <span className="break-all">{resource.source}</span> : null}
                                      {origin ? <span className="rounded-full bg-[#dcede3] px-2 py-0.5 font-medium text-[#174d37]">{origin}</span> : null}
                                      {time ? <span className="font-mono">{time}</span> : null}
                                    </span>
                                  </span>
                                  <ExternalLink className="mt-1 h-4 w-4 shrink-0 text-stone-400 transition group-hover:text-[#174d37]" />
                                </a>
                              );
                            })}
                          </section>
                        )}
                        {m.contextStatus?.resources === "unavailable" && (
                          <p className="text-sm text-gray-600">
                            {urduMessage ? "وسائل کی تلاش دستیاب نہیں تھی۔" : language === "roman_urdu" ?
                              "Wasail ki talash dastiyab nahin thi." : "Resource search was unavailable."}
                          </p>
                        )}
                        {m.contextStatus?.memory === "unavailable" && (
                          <p className="text-sm text-gray-600">
                            {urduMessage ? "سیکھنے کی سابقہ معلومات دستیاب نہیں تھیں۔" : language === "roman_urdu" ?
                              "Seekhne ki pichhli maloomat dastiyab nahin thi." : "Learner memory was unavailable."}
                          </p>
                        )}
                      </>
                    ) : (
                      <p className="whitespace-pre-wrap text-base md:text-lg">{m.content}</p>
                    )}
                  </div>
                </div>
              );
            })}
            {sending ? (
              <div className="flex justify-start">
                <div className="rounded-2xl border border-[#d6d3d1]/40 bg-white px-4 py-3 text-base text-gray-600 md:px-5 md:py-4 md:text-lg">
                  {urdu ? "سوچ رہا ہے…" : "Sparky is thinking…"}
                </div>
              </div>
            ) : null}
          </div>

          <footer className="border-t border-[#d6d3d1]/30 bg-white p-4 sm:p-6">
            {sendError && <p role="alert" className="mb-3 text-sm text-red-700">{sendError}</p>}
            <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
              <textarea
                className="min-h-[56px] flex-1 resize-none rounded-xl border border-[#d6d3d1]/45 bg-[#fafaf9] px-4 py-3 text-base outline-none transition focus:border-[#174d37] focus:ring-2 focus:ring-[#174d37]/25 md:min-h-[60px] md:px-5 md:py-3.5 md:text-lg"
                placeholder={urdu ? "اپنا سوال لکھیں…" : "Ask Sparky anything…"}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void send();
                  }
                }}
                disabled={busy}
                rows={2}
              />
              <button
                type="button"
                onClick={() => void send()}
                disabled={busy || !input.trim()}
                className="inline-flex shrink-0 items-center justify-center rounded-xl bg-[#174d37] px-6 py-3.5 text-base font-bold text-white transition hover:opacity-95 disabled:bg-[#d6d3d1] disabled:text-gray-600 md:px-8 md:text-lg"
              >
                {urdu ? "بھیجیں" : "Send"}
              </button>
            </div>
          </footer>
        </section>
      </main>
    </div>
  );
}
