"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import { learnerFetch } from "@/lib/backendUrl";
import { localDateKey } from "@/components/chat/dayLabels";
import type { ChatMsg, SessionRow } from "@/components/chat/types";

/** Where to send someone who is not signed in, bringing them back to this chat (and any ?q= question) afterwards. */
function loginRedirect(): string {
  const back = typeof window === "undefined" ? "/sparky" : `/sparky${window.location.search}`;
  return `/login?returnTo=${encodeURIComponent(back)}`;
}

/** All chat state and backend calls. The components only draw what this returns. */
export function useChatSession() {
  const router = useRouter();
  const { user, isLoading } = useAuth();
  const { t } = useLanguage();
  const token = user?.sessionToken;

  const [sessions, setSessions] = useState<SessionRow[]>([]);
  const [selectedDateKey, setSelectedDateKey] = useState(localDateKey);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [input, setInput] = useState("");
  const [loadingSessions, setLoadingSessions] = useState(false);
  const [sending, setSending] = useState(false);
  const [translating, setTranslating] = useState<string | null>(null);
  const [sendError, setSendError] = useState("");
  const retryTurn = useRef<{ id: string; dateKey: string; text: string } | null>(null);
  const busy = sending || translating !== null;

  useEffect(() => {
    if (!isLoading && !token) router.replace(loginRedirect());
  }, [isLoading, token, router]);

  const loadSessions = useCallback(async () => {
    if (!token) return;
    setLoadingSessions(true);
    try {
      const res = await learnerFetch("/api/sparky/sessions", { sessionToken: token });
      if (res.status === 401) router.replace(loginRedirect());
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
        if (res.status === 401) router.replace(loginRedirect());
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

  const unavailableText = () =>
    t(
      "Chat with Ustaad is unavailable right now. Please try again shortly.",
      "استاد سے چیٹ اس وقت دستیاب نہیں ہے۔ براہ کرم تھوڑی دیر بعد دوبارہ کوشش کریں۔",
      "Ustaad se chat is waqt dastiyab nahin hai. Baraye meherbani thori der baad dobara koshish karein."
    );

  const send = async () => {
    const text = input.trim();
    if (!text || busy || !token) return;
    const previous = retryTurn.current;
    const turn =
      previous?.text === text && previous.dateKey === selectedDateKey
        ? previous
        : { id: crypto.randomUUID(), dateKey: selectedDateKey, text };
    retryTurn.current = turn;
    setSending(true);
    setSendError("");
    try {
      const res = await learnerFetch("/api/sparky/chat", { sessionToken: token }, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, dateKey: selectedDateKey, turnId: turn.id }),
      });
      if (res.status === 401) {
        router.replace(loginRedirect());
        return;
      }
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const body = data as { error?: string; code?: string };
        // The tutor being down or busy is always shown in the site language, whatever the backend wrote.
        if (res.status >= 500 || body.code === "tutor_unavailable") throw new Error(unavailableText());
        throw new Error(body.error || t("Request failed.", "درخواست ناکام ہو گئی۔", "Darkhwast nakaam ho gayi."));
      }
      setMessages(Array.isArray(data.messages) ? data.messages : []);
      setInput("");
      retryTurn.current = null;
      await loadSessions();
    } catch (error) {
      // Browser network errors are English text, so they get the same translated message.
      setSendError(error instanceof Error && !(error instanceof TypeError) && error.message ? error.message : unavailableText());
    } finally {
      setSending(false);
    }
  };

  const retryTranslation = async (turnId?: string) => {
    if (!turnId || busy || !token) return;
    setTranslating(turnId);
    try {
      const res = await learnerFetch(`/api/sparky/chat/${encodeURIComponent(turnId)}/localize`, { sessionToken: token }, { method: "POST" });
      if (res.status === 401) {
        router.replace(loginRedirect());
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

  const goToToday = () => {
    setSelectedDateKey(localDateKey());
    void loadSessions();
  };

  return {
    isLoading, token, user, sessions, selectedDateKey, setSelectedDateKey, messages,
    input, setInput, loadingSessions, sending, translating, sendError, busy,
    send, retryTranslation, goToToday, todayKey: localDateKey(),
  };
}

export type ChatSession = ReturnType<typeof useChatSession>;
