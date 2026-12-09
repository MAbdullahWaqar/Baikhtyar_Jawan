"use client";

import { useEffect, useRef, useState } from "react";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { useLanguage } from "@/hooks/useLanguage";
import ChatHeader from "@/components/chat/ChatHeader";
import ChatSidebar from "@/components/chat/ChatSidebar";
import Composer from "@/components/chat/Composer";
import EmptyChat from "@/components/chat/EmptyChat";
import MessageBubble from "@/components/chat/MessageBubble";
import TypingIndicator from "@/components/chat/TypingIndicator";
import { useChatSession } from "@/components/chat/useChatSession";

/** Chat with Ustaad: history on the side, the conversation in the middle, the message box at the bottom. */
export default function ChatPage() {
  const chat = useChatSession();
  const { urdu, t } = useLanguage();
  const [historyOpen, setHistoryOpen] = useState(false);
  const [focusSignal, setFocusSignal] = useState(0);
  const scrollRef = useRef<HTMLDivElement>(null);

  // A question passed in the address (for example from the engine drawing) is typed into the box, ready to send.
  const { setInput } = chat;
  useEffect(() => {
    const question = new URLSearchParams(window.location.search).get("q");
    if (question) {
      setInput(question.slice(0, 300));
      setFocusSignal((n) => n + 1);
    }
  }, [setInput]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [chat.messages, chat.sending]);

  if (chat.isLoading) {
    return (
      <div className="page-bg flex min-h-screen flex-col text-brand-900">
        <SiteHeader />
        <div className="flex flex-1 items-center justify-center text-brand-600">{t("Loading…", "لوڈ ہو رہا ہے…", "Load ho raha hai…")}</div>
      </div>
    );
  }
  if (!chat.token) return null;

  const selectDay = (dateKey: string) => {
    chat.setSelectedDateKey(dateKey);
    setHistoryOpen(false);
  };

  return (
    <div className={`page-bg flex min-h-screen flex-col text-brand-900 ${urdu ? "urdu-text" : ""}`}>
      <SiteHeader />
      <main className={`mx-auto grid w-full max-w-7xl flex-1 gap-4 px-3 py-4 sm:px-6 lg:grid-cols-[19rem_minmax(0,1fr)] lg:overflow-hidden ${
          // Urdu pages are drawn 18% larger (see language.css), so the fixed height is divided to match.
          urdu ? "lg:h-[calc(100svh/1.18-68px)]" : "lg:h-[calc(100svh-68px)]"
        }`}>
        <div className={`${historyOpen ? "block" : "hidden"} max-h-[60vh] lg:block lg:max-h-none lg:min-h-0`}>
          <ChatSidebar
            sessions={chat.sessions}
            loading={chat.loadingSessions}
            selectedDateKey={chat.selectedDateKey}
            todayKey={chat.todayKey}
            busy={chat.busy}
            onSelect={selectDay}
            onToday={() => {
              chat.goToToday();
              setHistoryOpen(false);
            }}
          />
        </div>

        <section className="flex min-h-[70vh] min-w-0 flex-col overflow-hidden rounded-2xl border-2 border-brand-900 bg-white shadow-[6px_6px_0_0_rgba(24,21,18,0.9)] lg:min-h-0">
          <ChatHeader dateKey={chat.selectedDateKey} onToggleHistory={() => setHistoryOpen((open) => !open)} />

          <div ref={scrollRef} className="min-h-0 flex-1 space-y-5 overflow-y-auto bg-brand-50/70 px-4 py-6 sm:px-7">
            {chat.messages.length === 0 && !chat.sending ? (
              <EmptyChat
                onPick={(question) => {
                  chat.setInput(question);
                  setFocusSignal((n) => n + 1);
                }}
              />
            ) : null}
            {chat.messages.map((m, idx) => (
              <MessageBubble
                key={`${idx}-${m.at ?? ""}-${m.role}`}
                message={m}
                fallbackLanguage={chat.user?.preferredLanguage}
                retrying={chat.translating === m.turnId}
                busy={chat.busy}
                onRetryTranslation={(turnId) => void chat.retryTranslation(turnId)}
              />
            ))}
            {chat.sending ? <TypingIndicator /> : null}
          </div>

          <Composer
            value={chat.input}
            onChange={chat.setInput}
            onSend={() => void chat.send()}
            busy={chat.busy}
            sending={chat.sending}
            error={chat.sendError}
            focusSignal={focusSignal}
          />
        </section>
      </main>
    </div>
  );
}
