"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { learnerFetch } from "@/lib/backendUrl";
import { normalizeLanguage } from "@/lib/uiLanguage";
import type { Draft, Step } from "./copy";

type Phase = "loading" | "load_failed" | "draft" | "processing" | "failed" | "complete";
type State = {status: "draft" | "processing" | "failed"; draft: Draft} | {status: "complete"; user: AuthUser};
type SetupError = "required" | "tooLong" | "unavailable" | "translationFailed";

class SetupRequestError extends Error {
  constructor(readonly reason: SetupError) {
    super(reason);
  }
}

function errorReason(error: unknown): SetupError {
  return error instanceof SetupRequestError ? error.reason : "unavailable";
}

export function useOnboarding() {
  const router = useRouter();
  const { user, setUser, logout, isLoading } = useAuth();
  const token = user?.sessionToken;
  const [draft, setDraft] = useState<Draft>(() => ({
    preferredLanguage: normalizeLanguage(user?.preferredLanguage ?? "urdu"),
    teachingStyle: "",
    startingPoint: "",
    experience: "",
    learningDetails: "",
    step: 1,
  }));
  const [phase, setPhase] = useState<Phase>("loading");
  const [error, setError] = useState<SetupError | null>(null);
  const [busy, setBusy] = useState(false);
  const savedDraft = useRef("");

  const request = useCallback(async (method = "GET", value?: Draft, signal?: AbortSignal, retry = false) => {
    const response = await learnerFetch(retry ? "/api/onboarding?retry=1" : "/api/onboarding", { sessionToken: token }, {
      method,
      headers: value ? { "Content-Type": "application/json" } : undefined,
      body: value ? JSON.stringify(value) : undefined,
      signal,
    });
    if (response.status === 401) logout();
    const result = await response.json();
    if (!response.ok) {
      const reason = result.code === "translation_failed" ? "translationFailed"
        : result.code === "incomplete_answers" || result.code === "invalid_answers" ? "required" : "unavailable";
      throw new SetupRequestError(reason);
    }
    return result as State;
  }, [logout, token]);

  const apply = useCallback((state: State) => {
    setPhase(state.status);
    setError(null);
    if (state.status === "complete") {
      setUser(state.user);
      router.replace("/dashboard");
    } else {
      savedDraft.current = JSON.stringify(state.draft);
      setDraft(state.draft);
    }
  }, [router, setUser]);

  const refresh = useCallback((signal?: AbortSignal) => {
    return request("GET", undefined, signal).then((state) => {
      if (!signal?.aborted) apply(state);
    }).catch((err) => {
      if (!signal?.aborted) {
        setError(errorReason(err));
        setPhase("load_failed");
      }
    });
  }, [apply, request]);

  useEffect(() => {
    if (isLoading) return;
    if (!token) {
      router.replace("/login?returnTo=/onboarding");
      return;
    }
    const controller = new AbortController();
    void refresh(controller.signal);
    return () => controller.abort();
  }, [isLoading, refresh, router, token]);

  useEffect(() => {
    if (phase !== "processing") return;
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const state = await request("GET", undefined, controller.signal);
        if (controller.signal.aborted) return;
        if (state.status !== "processing") {
          apply(state);
          return;
        }
        setError(null);
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(errorReason(err));
      }
      timer = setTimeout(poll, 2500);
    }
    timer = setTimeout(poll, 1800);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [apply, phase, request]);

  useEffect(() => {
    const serialized = JSON.stringify(draft);
    if (phase !== "draft" || busy || serialized === savedDraft.current) return;
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const state = await request("PUT", draft, controller.signal);
        if (controller.signal.aborted) return;
        if (state.status === "draft") {
          savedDraft.current = serialized;
        } else {
          apply(state);
        }
      } catch {
        // Continue and Finish also save explicitly and surface any failure.
      }
    }, 700);
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
  }, [apply, busy, draft, phase, request]);

  function edit<K extends keyof Draft>(field: K, value: Draft[K]) {
    setDraft((current) => ({ ...current, [field]: value }));
    setError(null);
  }

  async function move(step: Step) {
    setBusy(true);
    setError(null);
    try {
      apply(await request("PUT", { ...draft, step }));
    } catch (err) {
      setError(errorReason(err));
    } finally {
      setBusy(false);
    }
  }

  async function finish(retry = false) {
    setBusy(true);
    setError(null);
    try {
      if (!retry) {
        const saved = await request("PUT", draft);
        if (saved.status !== "draft") {
          apply(saved);
          return;
        }
        savedDraft.current = JSON.stringify(draft);
      }
      apply(await request("POST", retry ? undefined : draft, undefined, retry));
    } catch (err) {
      setError(errorReason(err));
    } finally {
      setBusy(false);
    }
  }

  return { draft, phase, busy, error, setError, edit, move, finish, refresh, logout };
}
