"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, ArrowLeft, ArrowRight, Check, CheckCircle2, IdCard, Lock, Mail, MapPin, Phone, User } from "lucide-react";
import { backendUrl } from "@/lib/backendUrl";
import { AuthField, AuthShell, PrimaryButton } from "@/app/components/AuthUI";

const PAKISTAN_CITIES = [
  "Karachi", "Lahore", "Faisalabad", "Rawalpindi", "Multan", "Hyderabad",
  "Gujranwala", "Peshawar", "Islamabad", "Quetta", "Sialkot", "Bahawalpur",
  "Sargodha", "Sukkur", "Larkana", "Sheikhupura", "Mardan", "Rahim Yar Khan",
  "Gujrat", "Kasur", "Dera Ghazi Khan", "Mingora", "Sahiwal", "Nawabshah",
  "Okara", "Mirpur Khas", "Chiniot", "Kamoke", "Sadiqabad", "Burewala",
  "Jacobabad", "Muzaffargarh", "Muridke", "Jhang", "Mandi Bahauddin",
  "Sanghar", "Chakwal", "Tando Adam Khan", "Gojra", "Bahawalnagar",
  "Pakpattan", "Daska", "Turbat", "Other",
];

type FormState = {
  firstName: string;
  lastName: string;
  city: string;
  phone: string;
  cnic: string;
  email: string;
  password: string;
};

type Errors = Partial<Record<keyof FormState, string>>;

const STEPS = ["Account", "About you", "Learning"];

function passwordStrength(pw: string): { score: number; label: string } {
  let score = 0;
  if (pw.length >= 6) score++;
  if (pw.length >= 10) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/\d/.test(pw) || /[^A-Za-z0-9]/.test(pw)) score++;
  const label = pw.length === 0 ? "" : score <= 1 ? "Weak" : score === 2 ? "Okay" : score === 3 ? "Good" : "Strong";
  return { score, label };
}

export default function RegisterPage() {
  const router = useRouter();
  const [step, setStep] = useState(0);
  /** Stored as the user's `preferredLanguage` for lessons and the dashboard. */
  const [language, setLanguage] = useState<"english" | "urdu">("english");
  const [form, setForm] = useState<FormState>({ firstName: "", lastName: "", city: "", phone: "", cnic: "", email: "", password: "" });
  const [errors, setErrors] = useState<Errors>({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const set = (key: keyof FormState) => (value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    if (errors[key]) setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const validate = (which: number): Errors => {
    const e: Errors = {};
    if (which === 0) {
      if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) e.email = "Enter a valid email address.";
      if (form.password.length < 6) e.password = "Use at least 6 characters.";
    }
    if (which === 1) {
      if (!form.firstName.trim()) e.firstName = "Required.";
      if (!form.lastName.trim()) e.lastName = "Required.";
      if (!form.city) e.city = "Choose your city.";
      if (form.phone.replace(/\D/g, "").length < 10) e.phone = "Enter a valid phone number.";
      if (form.cnic.length !== 13) e.cnic = "CNIC must be 13 digits.";
    }
    return e;
  };

  const next = () => {
    const e = validate(step);
    setErrors(e);
    if (Object.keys(e).length === 0) setStep((s) => s + 1);
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (step < 2) {
      next();
      return;
    }
    setLoading(true);
    setMessage(null);

    try {
      const response = await fetch(backendUrl("/api/register"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...form, preferredLanguage: language }),
      });

      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        console.error("Register API returned non-JSON:", (await response.text())?.slice(0, 200));
        throw new Error("We could not reach the server. Please try again in a moment.");
      }
      let data: { error?: string };
      try {
        data = await response.json();
      } catch {
        throw new Error("Something went wrong. Please try again.");
      }
      if (!response.ok) {
        throw new Error(data.error || "Registration failed.");
      }

      setMessage({ type: "success", text: "Account created! Taking you to sign in…" });
      setTimeout(() => router.push("/login?registered=1"), 900);
    } catch (error) {
      const text =
        error instanceof TypeError
          ? "We could not reach the server. Please try again in a moment."
          : error instanceof Error
            ? error.message
            : "Something went wrong.";
      setMessage({ type: "error", text });
      setLoading(false);
    }
  };

  const strength = passwordStrength(form.password);
  const strengthColor = ["bg-stone-200", "bg-rose-400", "bg-amber-400", "bg-emerald-400", "bg-emerald-500"][strength.score];

  return (
    <AuthShell
      headline={
        <>
          Start learning in <span className="text-spark-400">three quick steps</span>
        </>
      }
      subline="Create your profile and the system starts adapting to you from your very first quiz."
      rightTop={
        <p className="text-sm text-stone-500">
          Already a member?{" "}
          <Link href="/login" className="font-semibold text-brand-700 hover:underline">
            Sign in
          </Link>
        </p>
      }
    >
      {/* progress */}
      <ol className="mb-9 flex items-center" aria-label="Progress">
        {STEPS.map((label, i) => {
          const done = i < step;
          const active = i === step;
          return (
            <li key={label} className={`flex items-center ${i < STEPS.length - 1 ? "flex-1" : ""}`}>
              <span className="flex items-center gap-2.5">
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-full text-xs font-bold transition ${
                    done ? "bg-brand-800 text-white" : active ? "bg-brand-800 text-white ring-4 ring-brand-100" : "bg-stone-100 text-stone-400"
                  }`}
                >
                  {done ? <Check className="h-4 w-4" /> : i + 1}
                </span>
                <span className={`hidden text-sm font-medium sm:inline ${active || done ? "text-brand-900" : "text-stone-400"}`}>{label}</span>
              </span>
              {i < STEPS.length - 1 && <span className={`mx-3 h-0.5 flex-1 rounded transition ${done ? "bg-brand-700" : "bg-stone-200"}`} />}
            </li>
          );
        })}
      </ol>

      <form onSubmit={handleSubmit} noValidate>
        {step === 0 && (
          <div className="space-y-5">
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-brand-900 sm:text-[2rem]">Create your account</h1>
              <p className="mt-2 text-stone-500">You will use these to sign in.</p>
            </div>
            <AuthField label="Email" icon={Mail} type="email" value={form.email} onChange={set("email")} placeholder="you@example.com" autoComplete="email" inputMode="email" error={errors.email} />
            <div>
              <AuthField label="Password" icon={Lock} type="password" value={form.password} onChange={set("password")} placeholder="Create a password" autoComplete="new-password" error={errors.password} hint={errors.password ? undefined : "At least 6 characters."} />
              {form.password && (
                <div className="mt-2.5 flex items-center gap-3">
                  <div className="flex flex-1 gap-1">
                    {[1, 2, 3, 4].map((n) => (
                      <span key={n} className={`h-1.5 flex-1 rounded-full transition ${n <= strength.score ? strengthColor : "bg-stone-200"}`} />
                    ))}
                  </div>
                  <span className="w-12 text-xs font-medium text-stone-500">{strength.label}</span>
                </div>
              )}
            </div>
          </div>
        )}

        {step === 1 && (
          <div className="space-y-5">
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-brand-900 sm:text-[2rem]">Tell us about you</h1>
              <p className="mt-2 text-stone-500">This helps us set up your learner profile.</p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <AuthField label="First name" icon={User} value={form.firstName} onChange={set("firstName")} placeholder="First name" autoComplete="given-name" error={errors.firstName} />
              <AuthField label="Last name" icon={User} value={form.lastName} onChange={set("lastName")} placeholder="Last name" autoComplete="family-name" error={errors.lastName} />
            </div>

            <div>
              <label htmlFor="city" className="mb-1.5 block text-sm font-medium text-stone-700">City</label>
              <div
                className={`group flex h-12 items-center gap-3 rounded-xl border bg-white px-3.5 shadow-sm transition focus-within:ring-4 ${
                  errors.city ? "border-rose-300 focus-within:ring-rose-100" : "border-stone-200 hover:border-stone-300 focus-within:border-brand-500 focus-within:ring-brand-100"
                }`}
              >
                <MapPin className="h-[18px] w-[18px] shrink-0 text-stone-400 transition group-focus-within:text-brand-600" />
                <select
                  id="city"
                  value={form.city}
                  onChange={(e) => set("city")(e.target.value)}
                  className={`h-full min-w-0 flex-1 border-0 bg-transparent text-[15px] focus:outline-none ${form.city ? "text-stone-900" : "text-stone-400"}`}
                >
                  <option value="">Select your city</option>
                  {PAKISTAN_CITIES.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
              {errors.city && <p className="mt-1.5 text-xs font-medium text-rose-600">{errors.city}</p>}
            </div>

            <AuthField label="Phone number" icon={Phone} type="tel" value={form.phone} onChange={set("phone")} placeholder="03XX XXXXXXX" autoComplete="tel" inputMode="tel" error={errors.phone} />
            <AuthField
              label="CNIC"
              icon={IdCard}
              value={form.cnic}
              onChange={(v) => {
                const digits = v.replace(/\D/g, "");
                if (digits.length <= 13) set("cnic")(digits);
              }}
              placeholder="13 digits, no dashes"
              inputMode="numeric"
              maxLength={13}
              error={errors.cnic}
              hint="Used to verify your identity for training records."
            />
          </div>
        )}

        {step === 2 && (
          <div className="space-y-5">
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-brand-900 sm:text-[2rem]">How would you like to learn?</h1>
              <p className="mt-2 text-stone-500">Pick the language for your lessons and tutor replies.</p>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {[
                { id: "english" as const, title: "English", body: "Lessons and tutor replies in English.", sample: "Aa" },
                { id: "urdu" as const, title: "اردو", body: "اسباق اور ٹیوٹر کے جوابات اردو میں۔", sample: "اُ" },
              ].map((opt) => {
                const selected = language === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setLanguage(opt.id)}
                    aria-pressed={selected}
                    className={`relative rounded-2xl border p-5 text-start transition ${
                      selected ? "border-brand-600 bg-brand-50 ring-2 ring-brand-600/30" : "border-stone-200 bg-white hover:border-brand-300 hover:bg-stone-50"
                    }`}
                  >
                    <span className={`flex h-10 w-10 items-center justify-center rounded-xl text-lg font-bold ${selected ? "bg-brand-800 text-white" : "bg-stone-100 text-stone-500"}`}>
                      {opt.sample}
                    </span>
                    <span className="mt-3 block text-base font-semibold text-stone-900">{opt.title}</span>
                    <span className="mt-1 block text-sm leading-snug text-stone-500">{opt.body}</span>
                    {selected && (
                      <span className="absolute end-4 top-4 flex h-6 w-6 items-center justify-center rounded-full bg-brand-800 text-white">
                        <Check className="h-3.5 w-3.5" />
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
            <p className="text-sm text-stone-500">You can switch language, or choose Roman Urdu, any time from your dashboard.</p>
          </div>
        )}

        {message && (
          <div
            role={message.type === "error" ? "alert" : "status"}
            className={`mt-6 flex items-start gap-3 rounded-xl border px-4 py-3 text-sm ${
              message.type === "success" ? "border-emerald-200 bg-emerald-50 text-emerald-800" : "border-rose-200 bg-rose-50 text-rose-700"
            }`}
          >
            {message.type === "success" ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> : <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />}
            {message.text}
          </div>
        )}

        <div className="mt-8 flex items-center gap-3">
          {step > 0 && (
            <button
              type="button"
              onClick={() => {
                setMessage(null);
                setStep((s) => s - 1);
              }}
              className="flex h-12 shrink-0 items-center gap-2 rounded-xl border border-stone-200 bg-white px-5 text-sm font-semibold text-stone-700 transition hover:border-brand-300 hover:bg-brand-50"
            >
              <ArrowLeft className="h-4 w-4" />
              Back
            </button>
          )}
          <div className="flex-1">
            <PrimaryButton loading={loading}>
              {step < 2 ? "Continue" : loading ? "Creating account…" : "Create account"}
              {!loading && <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />}
            </PrimaryButton>
          </div>
        </div>
      </form>

    </AuthShell>
  );
}
