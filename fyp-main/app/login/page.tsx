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
import { isUrdu, type UILanguage } from "@/lib/uiLanguage";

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
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);
  const urdu = isUrdu(form.preferredLanguage);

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
        body: JSON.stringify({ ...form, preferredLanguage: form.preferredLanguage || undefined }),
      });

      let data: { error?: string; user?: AuthUser };
      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        const text = await response.text();
        console.error("Login API returned non-JSON:", text?.slice(0, 200));
        throw new Error(
          "Server error. Check that the API and database are configured (e.g. MONGODB_URI in .env.local)."
        );
      }
      try {
        data = await response.json();
      } catch {
        throw new Error("Server error. Invalid response. Please try again.");
      }

      if (!response.ok || !data.user) {
        throw new Error(data.error || "Login failed.");
      }

      setMessage({ type: "success", text: "Login successful! Redirecting..." });
      setUser(data.user);
      if (data.user.onboardingRequired) {
        router.replace("/onboarding");
      } else {
        setTimeout(() => router.push(returnTo), 900);
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : "Something went wrong.";
      setMessage({ type: "error", text: errorMessage });
    } finally {
      setLoading(false);
    }
  };

  const languages: { value: FormState["preferredLanguage"]; label: string }[] = [
    { value: "", label: urdu ? "محفوظ کردہ زبان استعمال کریں" : "Use saved preference" },
    { value: "english", label: "English" },
    { value: "urdu", label: "Urdu" },
    { value: "roman_urdu", label: "Roman Urdu" },
  ];

  return (
    <AuthShell
      urdu={urdu}
      headline={urdu ? "اپنے ذاتی تعلیمی پورٹل میں خوش آمدید" : "Welcome back to your personalized learning space"}
      blurb={
        urdu
          ? "کورسز تک رسائی حاصل کریں، اسیسمنٹس دیکھیں اور اپنی اے آئی ذاتی تعلیمی پیش رفت جاری رکھیں۔"
          : "Access courses, track assessments, and continue your AI-personalized journey. Login to pick up where you left off."
      }
      eyebrow={urdu ? "خوش آمدید" : "Welcome back"}
      title={urdu ? "لاگ اِن" : "Login"}
      subtitle={urdu ? `${BRAND.name} کے ساتھ سیکھنا جاری رکھیں۔` : `Continue learning with ${BRAND.name}.`}
    >
      <form className="space-y-5" onSubmit={handleSubmit}>
        <TextField
          required
          type="email"
          label={urdu ? "ای میل" : "Email"}
          value={form.email}
          onChange={(e) => handleChange("email")(e.target.value)}
          placeholder={urdu ? "آپ کی ای میل" : "you@example.com"}
        />
        <TextField
          required
          type="password"
          label={urdu ? "پاس ورڈ" : "Password"}
          value={form.password}
          onChange={(e) => handleChange("password")(e.target.value)}
          placeholder={urdu ? "اپنا پاس ورڈ درج کریں" : "Enter your password"}
        />

        <div>
          <FieldLabel>{urdu ? "سیکھنے کی زبان" : "Learning Language Preference"}</FieldLabel>
          <div className={`${fieldControl} flex flex-wrap items-center gap-x-5 gap-y-2`}>
            {languages.map((language) => (
              <RadioChoice
                key={language.value}
                name="preferredLanguage"
                label={language.label}
                checked={form.preferredLanguage === language.value}
                onChange={() => handleChange("preferredLanguage")(language.value)}
              />
            ))}
          </div>
        </div>

        <FormMessage message={message} />

        <Button type="submit" variant="dark" disabled={loading} className="w-full !py-4">
          {loading ? (urdu ? "لاگ اِن ہو رہا ہے..." : "Signing in...") : urdu ? "لاگ اِن" : "Login"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-brand-500">
        {urdu ? `${BRAND.name} پر نئے ہیں؟` : `New to ${BRAND.name}?`}{" "}
        <Link href="/register" className="font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4">
          {urdu ? "اکاؤنٹ بنائیں" : "Create an account"}
        </Link>
      </p>
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="paper-grid flex min-h-screen items-center justify-center">
          <p className="text-brand-500">Loading...</p>
        </div>
      }
    >
      <LoginForm />
    </Suspense>
  );
}
