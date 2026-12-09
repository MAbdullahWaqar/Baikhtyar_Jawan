"use client";

import { useCallback, useEffect, useState } from "react";
import { getBackendBaseUrl } from "@/lib/backendUrl";
import {
  buildPriorContext,
  fetchAgentStatus,
  requestFollowUp,
  requestLesson,
  requestQuickQuiz,
} from "@/components/lessons/api";
import { DEFAULT_PROFILE, DEFAULT_QUERY, DEFAULT_TOPIC, isTopicMode } from "@/components/lessons/constants";
import { buildPocketCardMarkdown, downloadMarkdown } from "@/components/lessons/pocketCard";
import type {
  AgentStatus,
  FollowUpItem,
  QuizItem,
  RecommendedResource,
  RetrievedSource,
  StudentProfile,
  Telemetry,
  TutorMode,
} from "@/components/lessons/types";

/** All state and actions of the Guided Lessons page; components stay purely presentational. */
export function useGuidedLesson() {
  const base = getBackendBaseUrl();

  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);

  const [profile, setProfile] = useState<StudentProfile>(DEFAULT_PROFILE);
  const [mode, setMode] = useState<TutorMode>("interactive_lesson");
  const [topic, setTopic] = useState(DEFAULT_TOPIC);
  const [query, setQuery] = useState(DEFAULT_QUERY);

  const [isLoading, setIsLoading] = useState(false);
  const [resultText, setResultText] = useState<string | null>(null);
  const [sources, setSources] = useState<RetrievedSource[]>([]);
  const [resources, setResources] = useState<RecommendedResource[]>([]);
  const [intent, setIntent] = useState<string | null>(null);
  const [evidenceSufficient, setEvidenceSufficient] = useState(true);
  const [maxRerankScore, setMaxRerankScore] = useState<number | null>(null);
  const [telemetry, setTelemetry] = useState<Telemetry | null>(null);

  const [followUps, setFollowUps] = useState<FollowUpItem[]>([]);
  const [followUpQuery, setFollowUpQuery] = useState("");
  const [isFollowUpLoading, setIsFollowUpLoading] = useState(false);

  const [quizOpen, setQuizOpen] = useState(false);
  const [quizItems, setQuizItems] = useState<QuizItem[]>([]);
  const [loadingQuiz, setLoadingQuiz] = useState(false);

  const subject = isTopicMode(mode) ? topic : query;

  const updateProfile = useCallback((patch: Partial<StudentProfile>) => setProfile((p) => ({ ...p, ...patch })), []);

  const checkStatus = useCallback(async () => {
    setLoadingStatus(true);
    setStatus(await fetchAgentStatus(base));
    setLoadingStatus(false);
  }, [base]);

  useEffect(() => {
    void checkStatus();
  }, [checkStatus]);

  const generate = async () => {
    setIsLoading(true);
    setResultText(null);
    setIntent(null);
    setEvidenceSufficient(true);
    setMaxRerankScore(null);
    setTelemetry(null);
    setFollowUps([]);
    setFollowUpQuery("");
    setSources([]);
    setResources([]);
    setQuizItems([]);
    setQuizOpen(false);

    try {
      const data = await requestLesson({ base, mode, topic, query, profile });
      if (data.intent) setIntent(data.intent);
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
    } catch (err) {
      setResultText("Network error: " + (err instanceof Error ? err.message : String(err)));
    } finally {
      setIsLoading(false);
    }
  };

  const sendFollowUp = async () => {
    const question = followUpQuery.trim();
    if (!question || !resultText || isFollowUpLoading || isLoading) return;

    const priorContext = buildPriorContext(resultText, followUps.filter((item) => !item.pending && item.answer));
    const settle = (answer: string) =>
      setFollowUps((prev) =>
        prev.map((item) => (item.pending && item.question === question ? { question, answer, pending: false } : item))
      );

    setIsFollowUpLoading(true);
    setFollowUpQuery("");
    setFollowUps((prev) => [...prev, { question, answer: "", pending: true }]);

    try {
      const data = await requestFollowUp({ base, mode, topic, query, profile, question, priorContext });
      const answer = String(data.response || data.lesson_plan || "").trim();
      settle(answer || "Error answering follow-up: " + (data.error || "Empty tutor response"));
      if (data.retrieved_sources?.length) setSources(data.retrieved_sources);
      if (answer && data.recommended_resources?.length) setResources(data.recommended_resources);
    } catch (err) {
      settle("Network error: " + (err instanceof Error ? err.message : String(err)));
    } finally {
      setIsFollowUpLoading(false);
    }
  };

  const openQuiz = async () => {
    setQuizOpen(true);
    if (quizItems.length > 0 || loadingQuiz) return;
    setLoadingQuiz(true);
    setQuizItems(await requestQuickQuiz(base, mode, topic, query, profile));
    setLoadingQuiz(false);
  };

  const exportPocketCard = () => {
    if (!resultText) return;
    downloadMarkdown(
      buildPocketCardMarkdown({ title: subject, text: resultText, profile, sources, status }),
      `workshop-card-${profile.skillLevel.toLowerCase()}.md`
    );
  };

  return {
    status, loadingStatus, checkStatus,
    profile, updateProfile,
    mode, setMode, topic, setTopic, query, setQuery,
    isLoading, generate,
    resultText, sources, resources, intent, evidenceSufficient, maxRerankScore, telemetry,
    followUps, followUpQuery, setFollowUpQuery, isFollowUpLoading, sendFollowUp,
    quizOpen, quizItems, loadingQuiz, openQuiz,
    exportPocketCard,
  };
}

export type GuidedLesson = ReturnType<typeof useGuidedLesson>;
