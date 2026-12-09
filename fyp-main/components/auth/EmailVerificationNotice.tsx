"use client";

import { useState } from "react";
import { MailCheck } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import { ApiError, resendVerification } from "@/lib/authApi";

/** Reminder shown to signed-in learners whose email address has not been confirmed yet. */
export default function EmailVerificationNotice() {
  const { user } = useAuth();
  const { t, pick } = useLanguage();
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle");
  const [error, setError] = useState<string | null>(null);

  if (!user || user.emailVerified !== false) return null;

  const resend = async () => {
    setState("sending");
    setError(null);
    try {
      await resendVerification(user.email);
      setState("sent");
    } catch (e) {
      setState("idle");
      setError(e instanceof ApiError ? e.text(pick) : t("Something went wrong.", "کچھ غلط ہو گیا۔", "Kuch ghalat ho gaya."));
    }
  };

  return (
    <div role="status" className="mb-6 flex flex-wrap items-center gap-3 rounded-2xl border-2 border-spark-400 bg-spark-300/25 px-5 py-4 text-sm text-brand-900">
      <MailCheck className="h-5 w-5 shrink-0" />
      <p className="min-w-0 flex-1 font-medium">
        {t(
          "Please confirm your email address. We sent a link to your inbox.",
          "براہ کرم اپنا ای میل ایڈریس تصدیق کریں۔ ہم نے آپ کے ان باکس میں لنک بھیجا ہے۔",
          "Baraye meherbani apna email address tasdeeq karein. Humne aap ke inbox mein link bheja hai."
        )}
      </p>
      <button
        type="button"
        onClick={resend}
        disabled={state !== "idle"}
        className="rounded-lg border-2 border-brand-900 px-4 py-2 text-xs font-extrabold uppercase tracking-wide transition hover:bg-brand-900 hover:text-[#f6f1e8] disabled:opacity-60"
      >
        {state === "sent"
          ? t("Link sent", "لنک بھیج دیا", "Link bhej diya")
          : t("Send the link again", "لنک دوبارہ بھیجیں", "Link dobara bhejein")}
      </button>
      {error ? <p role="alert" className="w-full text-xs font-bold text-red-700">{error}</p> : null}
    </div>
  );
}
