"use client";

import Link from "next/link";
import AuthShell from "@/components/forms/AuthShell";
import { Button } from "@/components/ui/Button";
import { FormMessage, SelectField, TextField } from "@/components/forms/fields";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { backendUrl } from "@/lib/backendUrl";
import { useLanguage } from "@/hooks/useLanguage";
import { ApiError } from "@/lib/authApi";
import {
  REGISTER_FIELD_ORDER,
  cleanRegisterValues,
  validateField,
  validateRegister,
  type RegisterErrors,
  type RegisterValues,
} from "@/lib/validation/registerForm";

const PAKISTAN_CITIES = [
  "Karachi", "Lahore", "Faisalabad", "Rawalpindi", "Multan", "Hyderabad",
  "Gujranwala", "Peshawar", "Islamabad", "Quetta", "Sialkot", "Bahawalpur",
  "Sargodha", "Sukkur", "Larkana", "Sheikhupura", "Mardan", "Rahim Yar Khan",
  "Gujrat", "Kasur", "Dera Ghazi Khan", "Mingora", "Sahiwal", "Nawabshah",
  "Okara", "Mirpur Khas", "Chiniot", "Kamoke", "Sadiqabad", "Burewala",
  "Jacobabad", "Muzaffargarh", "Muridke", "Jhang", "Mandi Bahauddin",
  "Sanghar", "Chakwal", "Tando Adam Khan", "Gojra", "Bahawalnagar",
  "Pakpattan", "Daska", "Turbat", "Other"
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

export default function RegisterPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const { language, t, pick } = useLanguage();
  const [form, setForm] = useState<FormState>({
    firstName: "",
    lastName: "",
    city: "",
    phone: "",
    cnic: "",
    email: "",
    password: "",
  });
  const [errors, setErrors] = useState<RegisterErrors>({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const handleChange = (key: keyof FormState) => (value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    // Once a field has been flagged, re-check it as the person fixes it.
    if (errors[key]) setErrors((prev) => ({ ...prev, [key]: validateField(key, value) ?? undefined }));
  };

  const checkOnBlur = (key: keyof FormState) => () => {
    const error = validateField(key, form[key]);
    setErrors((prev) => ({ ...prev, [key]: error ?? undefined }));
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setMessage(null);

    const found = validateRegister(form as RegisterValues);
    setErrors(found);
    const firstInvalid = REGISTER_FIELD_ORDER.find((field) => found[field]);
    if (firstInvalid) {
      document.getElementById(`register-${firstInvalid}`)?.focus();
      return;
    }
    setLoading(true);

    try {
      const response = await fetch(backendUrl("/api/register"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        // The language the visitor is already reading in becomes their starting preference.
        body: JSON.stringify({ ...cleanRegisterValues(form as RegisterValues), preferredLanguage: language }),
      });

      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        const text = await response.text();
        console.error("Register API returned non-JSON:", text?.slice(0, 200));
        throw new Error(
          t(
            "We could not reach the server. Please try again in a moment.",
            "سرور سے رابطہ نہیں ہو سکا۔ تھوڑی دیر بعد دوبارہ کوشش کریں۔",
            "Server se rabta nahin ho saka. Thori der baad dobara koshish karein."
          )
        );
      }
      let data: { error?: string; code?: string; field?: string; retryAfter?: number; user?: AuthUser };
      try {
        data = await response.json();
      } catch {
        throw new Error(t("Something went wrong. Please try again.", "کچھ غلط ہو گیا۔ دوبارہ کوشش کریں۔", "Kuch ghalat ho gaya. Dobara koshish karein."));
      }
      if (!response.ok || !data.user) {
        throw new ApiError({ ...data, error: data.error || t("Registration failed.", "رجسٹریشن ناکام ہو گئی۔", "Registration nakaam ho gayi.") });
      }

      setUser(data.user);
      router.replace("/onboarding");
    } catch (error) {
      if (error instanceof ApiError) {
        // A problem with one field (a taken email, CNIC or phone, a bad value) goes under that field.
        const field = error.info?.field;
        if (field && error.info) {
          setErrors((prev) => ({ ...prev, [field]: error.info!.text }));
          document.getElementById(`register-${field}`)?.focus();
        } else {
          setMessage({ type: "error", text: error.text(pick) });
        }
      } else {
        const errorMessage = error instanceof Error ? error.message : t("Something went wrong.", "کچھ غلط ہو گیا۔", "Kuch ghalat ho gaya.");
        setMessage({ type: "error", text: errorMessage });
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      headline={t("Join the Multilingual Personalized Vocational Training Platform", "کثیر لسانی اور ذاتی نوعیت کے ووکیشنل ٹریننگ پلیٹ فارم میں شامل ہوں", "Kasir-lisani aur zaati nauiyat ke Vocational Training platform mein shamil hon")}
      blurb={t("Build job-ready skills with AI-personalized learning paths. Register now to unlock your lessons, your AI tutor and your tailored dashboard.", "اے آئی سے ترتیب دیے گئے سیکھنے کے راستوں کے ساتھ جاب ریڈی مہارتیں حاصل کریں۔ اسباق، اپنے اے آئی ٹیوٹر اور اپنے ذاتی ڈیش بورڈ کے لیے ابھی رجسٹر کریں۔", "AI se tarteeb diye gaye seekhne ke raaston ke saath job-ready maharatein hasil karein. Sabaq, apne AI tutor aur apne zaati dashboard ke liye abhi register karein.")}
      eyebrow={t("Create Account", "اکاؤنٹ بنائیں", "Account Banayein")}
      title={t("Register", "رجسٹر کریں", "Register Karein")}
      subtitle={t("Start your learning journey in minutes.", "چند منٹ میں اپنا تعلیمی سفر شروع کریں۔", "Chand minute mein apna taleemi safar shuru karein.")}
    >
      <form className="space-y-5" noValidate onSubmit={handleSubmit}>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <TextField
            id="register-firstName"
            required
            type="text"
            autoComplete="given-name"
            label={t("First Name", "پہلا نام", "Pehla Naam")}
            value={form.firstName}
            onChange={(e) => handleChange("firstName")(e.target.value)}
            onBlur={checkOnBlur("firstName")}
            error={errors.firstName && pick(errors.firstName)}
            placeholder={t("Enter your first name", "اپنا پہلا نام لکھیں", "Apna pehla naam likhein")}
          />
          <TextField
            id="register-lastName"
            required
            type="text"
            autoComplete="family-name"
            label={t("Last Name", "آخری نام", "Aakhri Naam")}
            value={form.lastName}
            onChange={(e) => handleChange("lastName")(e.target.value)}
            onBlur={checkOnBlur("lastName")}
            error={errors.lastName && pick(errors.lastName)}
            placeholder={t("Enter your last name", "اپنا آخری نام لکھیں", "Apna aakhri naam likhein")}
          />
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <SelectField
            id="register-city"
            required
            label={t("Region (City in Pakistan)", "علاقہ (پاکستان کا شہر)", "Ilaqa (Pakistan ka shehar)")}
            value={form.city}
            onChange={(e) => handleChange("city")(e.target.value)}
            onBlur={checkOnBlur("city")}
            error={errors.city && pick(errors.city)}
          >
            <option value="">{t("Select your city", "اپنا شہر منتخب کریں", "Apna shehar muntakhib karein")}</option>
            {PAKISTAN_CITIES.map((city) => (
              <option key={city} value={city}>{city}</option>
            ))}
          </SelectField>
          <TextField
            id="register-phone"
            required
            type="tel"
            inputMode="tel"
            autoComplete="tel"
            maxLength={20}
            label={t("Phone Number", "فون نمبر", "Phone Number")}
            value={form.phone}
            // Only digits and the usual separators can be typed; the check below needs 10 to 13 digits.
            onChange={(e) => handleChange("phone")(e.target.value.replace(/[^\d+\s\-()]/g, ""))}
            onBlur={checkOnBlur("phone")}
            error={errors.phone && pick(errors.phone)}
            placeholder={t("e.g. 03001234567", "مثلاً 03001234567", "Masalan 03001234567")}
          />
        </div>

        <TextField
          id="register-cnic"
          required
          type="text"
          inputMode="numeric"
          label={t("CNIC", "شناختی کارڈ (CNIC)", "CNIC")}
          value={form.cnic}
          onChange={(e) => {
            const value = e.target.value.replace(/\D/g, "");
            if (value.length <= 13) handleChange("cnic")(value);
          }}
          onBlur={checkOnBlur("cnic")}
          error={errors.cnic && pick(errors.cnic)}
          placeholder={t("13-digit CNIC", "13 ہندسوں کا شناختی کارڈ نمبر", "13 hindson ka CNIC number")}
          maxLength={13}
          hint={t("13 digits, no dashes.", "13 ہندسے، بغیر ڈیش کے۔", "13 hindse, bagair dash ke.")}
        />
        <TextField
          id="register-email"
          required
          type="email"
          inputMode="email"
          autoComplete="email"
          label={t("Email", "ای میل", "Email")}
          value={form.email}
          onChange={(e) => handleChange("email")(e.target.value)}
          onBlur={checkOnBlur("email")}
          error={errors.email && pick(errors.email)}
          placeholder="you@example.com"
        />
        <TextField
          id="register-password"
          required
          type="password"
          autoComplete="new-password"
          label={t("Password", "پاس ورڈ", "Password")}
          value={form.password}
          onChange={(e) => handleChange("password")(e.target.value)}
          onBlur={checkOnBlur("password")}
          error={errors.password && pick(errors.password)}
          placeholder={t("Create a password", "پاس ورڈ بنائیں", "Password banayein")}
          hint={t("At least 6 characters.", "کم از کم 6 حروف۔", "Kam az kam 6 huroof.")}
        />

        <FormMessage message={message} />

        <Button type="submit" variant="dark" disabled={loading} className="w-full !py-4">
          {loading ? t("Creating account...", "اکاؤنٹ بن رہا ہے...", "Account ban raha hai...") : t("Create account", "اکاؤنٹ بنائیں", "Account banayein")}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-brand-500">
        {t("Already have an account?", "پہلے سے اکاؤنٹ ہے؟", "Pehle se account hai?")}{" "}
        <Link href="/login" className="font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4">
          {t("Login", "لاگ اِن", "Login")}
        </Link>
      </p>
    </AuthShell>
  );
}
