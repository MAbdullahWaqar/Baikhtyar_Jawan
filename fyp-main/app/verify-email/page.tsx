"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import PageShell from "@/components/layout/PageShell";
import { ButtonLink } from "@/components/ui/Button";
import { useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import { ApiError, verifyEmail } from "@/lib/authApi";

/** The link works once, so repeated renders (React development mode runs effects twice) share one request. */
const inFlight = new Map<string, Promise<void>>();

type State = { status: "checking" } | { status: "done" } | { status: "failed"; message: string };

function Verifier() {
  const token = useSearchParams().get("token") ?? "";
  const { user, setUser } = useAuth();
  const { t, pick } = useLanguage();
  const [state, setState] = useState<State>({ status: "checking" });

  useEffect(() => {
    let cancelled = false;
    const request = inFlight.get(token) ?? verifyEmail(token);
    inFlight.set(token, request);
    request
      .then(() => {
        if (cancelled) return;
        setState({ status: "done" });
        // A signed-in learner stops seeing the reminder straight away.
        if (user) setUser({ ...user, emailVerified: true });
      })
      .catch((error) => {
        if (cancelled) return;
        setState({
          status: "failed",
          message: error instanceof ApiError ? error.text(pick) : t("We could not reach the server. Please try again in a moment.", "سرور سے رابطہ نہیں ہو سکا۔ تھوڑی دیر بعد دوبارہ کوشش کریں۔", "Server se rabta nahin ho saka. Thori der baad dobara koshish karein."),
        });
      });
    return () => {
      cancelled = true;
    };
    // The link is single-use, so it must be sent exactly once.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  return (
    <div className="mx-auto flex max-w-lg flex-col items-center px-5 py-24 text-center">
      {state.status === "checking" && (
        <>
          <Loader2 className="h-12 w-12 animate-spin text-spark-600" />
          <h1 className="display mt-6 text-3xl">{t("Checking your link", "آپ کا لنک چیک ہو رہا ہے", "Aap ka link check ho raha hai")}</h1>
        </>
      )}
      {state.status === "done" && (
        <>
          <CheckCircle2 className="h-14 w-14 text-emerald-600" />
          <h1 className="display mt-6 text-4xl">{t("Email verified", "ای میل تصدیق ہو گئی", "Email tasdeeq ho gayi")}</h1>
          <p className="mt-3 text-brand-600">{t("Thank you. Your email address is confirmed.", "شکریہ۔ آپ کا ای میل ایڈریس تصدیق ہو چکا ہے۔", "Shukriya. Aap ka email address tasdeeq ho chuka hai.")}</p>
          <ButtonLink href={user ? "/dashboard" : "/login"} className="mt-8">
            {user ? t("Go to my dashboard", "میرے ڈیش بورڈ پر جائیں", "Mere dashboard par jaein") : t("Login", "لاگ اِن", "Login")}
          </ButtonLink>
        </>
      )}
      {state.status === "failed" && (
        <>
          <XCircle className="h-14 w-14 text-red-600" />
          <h1 className="display mt-6 text-3xl">{t("Could not verify", "تصدیق نہیں ہو سکی", "Tasdeeq nahin ho saki")}</h1>
          <p className="mt-3 text-brand-600">{state.message}</p>
          <p className="mt-6 text-sm text-brand-500">
            {t("You can ask for a new link from your dashboard or the login page.", "آپ ڈیش بورڈ یا لاگ اِن صفحے سے نیا لنک منگوا سکتے ہیں۔", "Aap dashboard ya login page se naya link mangwa sakte hain.")}{" "}
            <Link href="/login" className="font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4">
              {t("Login", "لاگ اِن", "Login")}
            </Link>
          </p>
        </>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <PageShell>
      <Suspense fallback={null}>
        <Verifier />
      </Suspense>
    </PageShell>
  );
}
