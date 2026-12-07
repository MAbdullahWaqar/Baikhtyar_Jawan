"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AlertCircle, ArrowRight, CheckCircle2, Lock, Mail } from "lucide-react";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { backendUrl } from "@/lib/backendUrl";
import { isUrdu, type UILanguage } from "@/lib/uiLanguage";
import { AuthField, AuthShell, PrimaryButton } from "@/app/components/AuthUI";

type FormState = {
  email: string;
  password: string;
  preferredLanguage: UILanguage;
};

const LANGS: { id: UILanguage; label: string }[] = [
  { id: "english", label: "English" },
  { id: "urdu", label: "اردو" },
  { id: "roman_urdu", label: "Roman Urdu" },
];

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnTo = searchParams.get("returnTo") || "/dashboard";
  const justRegistered = searchParams.get("registered") === "1";
  const { setUser } = useAuth();
  const [form, setForm] = useState<FormState>({ email: "", password: "", preferredLanguage: "english" });
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const urdu = isUrdu(form.preferredLanguage);
  const t = (en: string, ur: string) => (urdu ? ur : en);

  const handleChange = (key: keyof FormState) => (value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLoading(true);
    setMessage(null);

    try {
      const response = await fetch(backendUrl("/api/login"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });

      let data: { error?: string; user?: AuthUser };
      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        console.error("Login API returned non-JSON:", (await response.text())?.slice(0, 200));
        throw new Error(t("We could not reach the server. Please try again in a moment.", "سرور تک رسائی نہیں ہو سکی۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔"));
      }
      try {
        data = await response.json();
      } catch {
        throw new Error(t("Something went wrong. Please try again.", "کچھ غلط ہو گیا۔ براہ کرم دوبارہ کوشش کریں۔"));
      }

      if (!response.ok || !data.user) {
        throw new Error(data.error || t("Login failed.", "لاگ اِن ناکام ہوا۔"));
      }

      setMessage({ type: "success", text: t("Welcome back! Taking you in…", "خوش آمدید! آپ کو اندر لے جا رہے ہیں…") });
      setUser(data.user);
      setTimeout(() => router.push(returnTo), 700);
    } catch (error) {
      const text =
        error instanceof TypeError
          ? t("We could not reach the server. Please try again in a moment.", "سرور تک رسائی نہیں ہو سکی۔ براہ کرم کچھ دیر بعد دوبارہ کوشش کریں۔")
          : error instanceof Error
            ? error.message
            : t("Something went wrong.", "کچھ غلط ہو گیا۔");
      setMessage({ type: "error", text });
      setLoading(false);
    }
  };

  return (
    <AuthShell
      urdu={urdu}
      headline={
        urdu ? (
          "سیکھنا وہیں سے جاری رکھیں جہاں چھوڑا تھا"
        ) : (
          <>
            Pick up right <span className="text-spark-400">where you left off</span>
          </>
        )
      }
      subline={t(
        "Your level, your lessons and your tutor are all waiting for you.",
        "آپ کی سطح، آپ کے اسباق اور آپ کا ٹیوٹر سب آپ کا انتظار کر رہے ہیں۔"
      )}
      rightTop={
        <div className="inline-flex rounded-full bg-stone-100 p-1" role="group" aria-label="Language">
          {LANGS.map((l) => (
            <button
              key={l.id}
              type="button"
              onClick={() => handleChange("preferredLanguage")(l.id)}
              aria-pressed={form.preferredLanguage === l.id}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                form.preferredLanguage === l.id ? "bg-white text-brand-800 shadow-sm" : "text-stone-500 hover:text-stone-800"
              }`}
            >
              {l.label}
            </button>
          ))}
        </div>
      }
    >
      <p className="section-eyebrow">{t("Welcome back", "خوش آمدید")}</p>
      <h1 className="mt-3 text-3xl font-bold tracking-tight text-brand-900 sm:text-[2rem]">
        {t("Sign in to your account", "اپنے اکاؤنٹ میں لاگ اِن کریں")}
      </h1>
      <p className="mt-2 text-stone-500">{t("Enter your details to continue learning.", "سیکھنا جاری رکھنے کے لیے اپنی تفصیلات درج کریں۔")}</p>

      {justRegistered && !message && (
        <div className="mt-6 flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          {t("Your account is ready. Sign in to start learning.", "آپ کا اکاؤنٹ تیار ہے۔ سیکھنا شروع کرنے کے لیے لاگ اِن کریں۔")}
        </div>
      )}

      <form className="mt-8 space-y-5" onSubmit={handleSubmit} noValidate={false}>
        <AuthField
          label={t("Email", "ای میل")}
          icon={Mail}
          type="email"
          value={form.email}
          onChange={handleChange("email")}
          placeholder={t("you@example.com", "آپ کی ای میل")}
          autoComplete="email"
          inputMode="email"
        />
        <AuthField
          label={t("Password", "پاس ورڈ")}
          icon={Lock}
          type="password"
          value={form.password}
          onChange={handleChange("password")}
          placeholder={t("Enter your password", "اپنا پاس ورڈ درج کریں")}
          autoComplete="current-password"
        />

        {message && (
          <div
            role={message.type === "error" ? "alert" : "status"}
            className={`flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
              message.type === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-rose-200 bg-rose-50 text-rose-700"
            }`}
          >
            {message.type === "success" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            {message.text}
          </div>
        )}

        <PrimaryButton loading={loading}>
          {loading ? t("Signing in…", "لاگ اِن ہو رہا ہے…") : t("Sign in", "لاگ اِن")}
          {!loading && <ArrowRight className={`h-4 w-4 transition-transform group-hover:translate-x-0.5 ${urdu ? "rotate-180" : ""}`} />}
        </PrimaryButton>
      </form>

      <p className="mt-8 text-center text-sm text-stone-500">
        {t("New to Teachus?", "Teachus پر نئے ہیں؟")}{" "}
        <Link href="/register" className="font-semibold text-brand-700 hover:underline">
          {t("Create an account", "اکاؤنٹ بنائیں")}
        </Link>
      </p>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-white">
          <p className="text-stone-400">Loading…</p>
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
