"use client";

import Link from "next/link";
import { BRAND } from "@/lib/brand";
import AuthShell from "@/components/forms/AuthShell";
import { Button } from "@/components/ui/Button";
import { FormMessage, RadioChoice, TextField, FieldLabel, fieldControl } from "@/components/forms/fields";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { backendUrl } from "@/lib/backendUrl";
import { useLanguage } from "@/hooks/useLanguage";
import * as rules from "@/lib/validation/rules";
import { ApiError, resendVerification } from "@/lib/authApi";
import type { UILanguage } from "@/lib/uiLanguage";

type FormState = {
  email: string;
  password: string;
  preferredLanguage: UILanguage | "";
};

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const returnTo = searchParams.get("returnTo") || "/";
  const { setUser } = useAuth();
  const [form, setForm] = useState<FormState>({ email: "", password: "", preferredLanguage: "" });
  const [needsVerification, setNeedsVerification] = useState(false);
  const [resent, setResent] = useState(false);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const { t, pick, setLanguage } = useLanguage();

  const handleChange = (key: keyof FormState) => (value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const chooseLanguage = (value: FormState["preferredLanguage"]) => {
    handleChange("preferredLanguage")(value);
    // Picking a language here switches the whole site straight away; "saved preference" keeps the current one.
    if (value) void setLanguage(value);
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setMessage(null);

    const emailProblem = rules.email(form.email);
    const passwordProblem = form.password ? null : rules.required(form.password);
    setEmailError(emailProblem ? pick(emailProblem) : null);
    setPasswordError(passwordProblem ? pick(passwordProblem) : null);
    if (emailProblem || passwordProblem) {
      document.getElementById(emailProblem ? "login-email" : "login-password")?.focus();
      return;
    }
    setLoading(true);

    try {
      const response = await fetch(backendUrl("/api/login"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, email: form.email.trim(), preferredLanguage: form.preferredLanguage || undefined }),
      });

      let data: { error?: string; code?: string; retryAfter?: number; user?: AuthUser };
      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        const text = await response.text();
        console.error("Login API returned non-JSON:", text?.slice(0, 200));
        throw new Error(
          t(
            "We could not reach the server. Please try again in a moment.",
            "سرور سے رابطہ نہیں ہو سکا۔ تھوڑی دیر بعد دوبارہ کوشش کریں۔",
            "Server se rabta nahin ho saka. Thori der baad dobara koshish karein."
          )
        );
      }
      try {
        data = await response.json();
      } catch {
        throw new Error(t("Something went wrong. Please try again.", "کچھ غلط ہو گیا۔ دوبارہ کوشش کریں۔", "Kuch ghalat ho gaya. Dobara koshish karein."));
      }

      if (!response.ok || !data.user) {
        throw new ApiError({ ...data, error: data.error || t("Login failed.", "لاگ اِن ناکام ہو گیا۔", "Login nakaam ho gaya.") });
      }

      setMessage({ type: "success", text: t("Login successful! Redirecting...", "لاگ اِن کامیاب! آگے لے جایا جا رہا ہے…", "Login kamyab! Aap ko aagay le jaya ja raha hai…") });
      setUser(data.user);
      if (data.user.onboardingRequired) {
        router.replace("/onboarding");
      } else {
        setTimeout(() => router.push(returnTo), 900);
      }
    } catch (error) {
      setNeedsVerification(error instanceof ApiError && error.code === "email_not_verified");
      const errorMessage =
        error instanceof ApiError
          ? error.text(pick)
          : error instanceof Error
            ? error.message
            : t("Something went wrong.", "کچھ غلط ہو گیا۔", "Kuch ghalat ho gaya.");
      setMessage({ type: "error", text: errorMessage });
    } finally {
      setLoading(false);
    }
  };

  const languages: { value: FormState["preferredLanguage"]; label: string }[] = [
    { value: "", label: t("Use saved preference", "محفوظ کردہ زبان استعمال کریں", "Mehfooz shuda zaban istemal karein") },
    { value: "english", label: "English" },
    { value: "urdu", label: "اردو" },
    { value: "roman_urdu", label: "Roman Urdu" },
  ];

  return (
    <AuthShell
      headline={t("Welcome back to your personalized learning space", "اپنے ذاتی تعلیمی پورٹل میں خوش آمدید", "Apne zaati taleemi portal mein khush aamdeed")}
      blurb={t(
        "Access your lessons, chat with Ustaad, and continue your AI-personalized journey. Login to pick up where you left off.",
        "اپنے اسباق تک رسائی حاصل کریں، استاد سے چیٹ کریں اور اپنی اے آئی ذاتی تعلیمی پیش رفت جاری رکھیں۔",
        "Apne sabaq tak rasai hasil karein, Ustaad se chat karein aur apni AI zaati taleemi pesh-raft jari rakhein."
      )}
      eyebrow={t("Welcome back", "خوش آمدید", "Khush aamdeed")}
      title={t("Login", "لاگ اِن", "Login")}
      subtitle={t(`Continue learning with ${BRAND.name}.`, `${BRAND.name} کے ساتھ سیکھنا جاری رکھیں۔`, `${BRAND.name} ke saath seekhna jari rakhein.`)}
    >
      <form className="space-y-5" noValidate onSubmit={handleSubmit}>
        <TextField
          id="login-email"
          required
          type="email"
          inputMode="email"
          autoComplete="email"
          label={t("Email", "ای میل", "Email")}
          value={form.email}
          error={emailError}
          onChange={(e) => {
            handleChange("email")(e.target.value);
            if (emailError) setEmailError(null);
          }}
          placeholder={t("you@example.com", "آپ کی ای میل", "Aap ki email")}
        />
        <TextField
          id="login-password"
          required
          type="password"
          autoComplete="current-password"
          label={t("Password", "پاس ورڈ", "Password")}
          value={form.password}
          error={passwordError}
          onChange={(e) => {
            handleChange("password")(e.target.value);
            if (passwordError) setPasswordError(null);
          }}
          placeholder={t("Enter your password", "اپنا پاس ورڈ درج کریں", "Apna password likhein")}
        />

        <div>
          <FieldLabel>{t("Learning Language Preference", "سیکھنے کی زبان", "Seekhne ki zaban")}</FieldLabel>
          <div className={`${fieldControl} flex flex-wrap items-center gap-x-5 gap-y-2`}>
            {languages.map((language) => (
              <RadioChoice
                key={language.value}
                name="preferredLanguage"
                label={language.label}
                checked={form.preferredLanguage === language.value}
                onChange={() => chooseLanguage(language.value)}
              />
            ))}
          </div>
        </div>

        <FormMessage message={message} />
        {needsVerification ? (
          <button
            type="button"
            disabled={resent}
            onClick={async () => {
              try {
                await resendVerification(form.email.trim());
                setResent(true);
              } catch (error) {
                setMessage({ type: "error", text: error instanceof ApiError ? error.text(pick) : t("Something went wrong.", "کچھ غلط ہو گیا۔", "Kuch ghalat ho gaya.") });
              }
            }}
            className="text-sm font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4 disabled:no-underline disabled:opacity-60"
          >
            {resent
              ? t("A new link was sent. Check your inbox.", "نیا لنک بھیج دیا گیا۔ اپنا ان باکس دیکھیں۔", "Naya link bhej diya gaya. Apna inbox dekhein.")
              : t("Send the verification link again", "تصدیقی لنک دوبارہ بھیجیں", "Tasdeeqi link dobara bhejein")}
          </button>
        ) : null}

        <Button type="submit" variant="dark" disabled={loading} className="w-full !py-4">
          {loading ? t("Signing in...", "لاگ اِن ہو رہا ہے...", "Login ho raha hai...") : t("Login", "لاگ اِن", "Login")}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-brand-500">
        {t(`New to ${BRAND.name}?`, `${BRAND.name} پر نئے ہیں؟`, `${BRAND.name} par naye hain?`)}{" "}
        <Link href="/register" className="font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4">
          {t("Create an account", "اکاؤنٹ بنائیں", "Account banayein")}
        </Link>
      </p>
    </AuthShell>
  );
}

function LoginFallback() {
  const { t } = useLanguage();
  return (
    <div className="paper-grid flex min-h-screen items-center justify-center">
      <p className="text-brand-500">{t("Loading...", "لوڈ ہو رہا ہے…", "Load ho raha hai…")}</p>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<LoginFallback />}>
      <LoginForm />
    </Suspense>
  );
}
