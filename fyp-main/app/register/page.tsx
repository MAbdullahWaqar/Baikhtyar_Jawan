"use client";

import Link from "next/link";
import AuthShell from "@/components/forms/AuthShell";
import { Button } from "@/components/ui/Button";
import { FormMessage, SelectField, TextField } from "@/components/forms/fields";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useAuth, type AuthUser } from "@/contexts/AuthContext";
import { backendUrl } from "@/lib/backendUrl";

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
  const [form, setForm] = useState<FormState>({
    firstName: "",
    lastName: "",
    city: "",
    phone: "",
    cnic: "",
    email: "",
    password: "",
  });
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const handleChange = (key: keyof FormState) => (value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setLoading(true);
    setMessage(null);

    try {
      const response = await fetch(backendUrl("/api/register"), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });

      const contentType = response.headers.get("content-type") ?? "";
      if (!contentType.includes("application/json")) {
        const text = await response.text();
        console.error("Register API returned non-JSON:", text?.slice(0, 200));
        throw new Error(
          "Server error. Add MONGODB_URI to .env.local and ensure MongoDB is running."
        );
      }
      let data: { error?: string; user?: AuthUser };
      try {
        data = await response.json();
      } catch {
        throw new Error("Server error. Please try again.");
      }
      if (!response.ok || !data.user) {
        throw new Error(data.error || "Registration failed.");
      }

      setUser(data.user);
      router.replace("/onboarding");
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : "Something went wrong.";
      setMessage({ type: "error", text: errorMessage });
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthShell
      headline="Join the Multilingual Personalized Vocational Training Platform"
      blurb="Build job-ready skills with AI-personalized learning paths. Register now to unlock courses, assessments, and your tailored dashboard."
      eyebrow="Create Account"
      title="Register"
      subtitle="Start your learning journey in minutes."
    >
      <form className="space-y-5" onSubmit={handleSubmit}>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <TextField required type="text" label="First Name" value={form.firstName} onChange={(e) => handleChange("firstName")(e.target.value)} placeholder="Enter your first name" />
          <TextField required type="text" label="Last Name" value={form.lastName} onChange={(e) => handleChange("lastName")(e.target.value)} placeholder="Enter your last name" />
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <SelectField required label="Region (City in Pakistan)" value={form.city} onChange={(e) => handleChange("city")(e.target.value)}>
            <option value="">Select your city</option>
            {PAKISTAN_CITIES.map((city) => (
              <option key={city} value={city}>{city}</option>
            ))}
          </SelectField>
          <TextField required type="tel" label="Phone Number" value={form.phone} onChange={(e) => handleChange("phone")(e.target.value)} placeholder="Enter your phone number" />
        </div>

        <TextField
          required
          type="text"
          label="CNIC"
          value={form.cnic}
          onChange={(e) => {
            const value = e.target.value.replace(/\D/g, "");
            if (value.length <= 13) handleChange("cnic")(value);
          }}
          placeholder="13-digit CNIC"
          maxLength={13}
          hint="13 digits, no dashes."
        />
        <TextField required type="email" label="Email" value={form.email} onChange={(e) => handleChange("email")(e.target.value)} placeholder="you@example.com" />
        <TextField required type="password" minLength={6} label="Password" value={form.password} onChange={(e) => handleChange("password")(e.target.value)} placeholder="Create a password" hint="At least 6 characters." />

        <FormMessage message={message} />

        <Button type="submit" variant="dark" disabled={loading} className="w-full !py-4">
          {loading ? "Creating account..." : "Create account"}
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-brand-500">
        Already have an account?{" "}
        <Link href="/login" className="font-extrabold text-brand-900 underline decoration-spark-500 decoration-2 underline-offset-4">
          Login
        </Link>
      </p>
    </AuthShell>
  );
}
