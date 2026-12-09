import type { Text3 } from "@/lib/i18n/text";

/** Each rule returns the message to show, or null when the value is fine. */
export type Rule = (value: string) => Text3 | null;

const msg = {
  required: { en: "This field is required.", ur: "یہ خانہ ضروری ہے۔", ru: "Yeh khana zaruri hai." },
  name: {
    en: "Use letters only. Spaces, - and ' are fine.",
    ur: "صرف حروف استعمال کریں۔ خالی جگہ، - اور ' ٹھیک ہیں۔",
    ru: "Sirf huroof istemal karein. Space, - aur ' theek hain.",
  },
  email: {
    en: "Enter a valid email address, like name@example.com.",
    ur: "درست ای میل ایڈریس لکھیں، جیسے name@example.com۔",
    ru: "Durust email address likhein, jaise name@example.com.",
  },
  phone: {
    en: "Phone number must be numbers only, 10 to 13 digits (for example 03001234567).",
    ur: "فون نمبر صرف ہندسوں پر مشتمل ہو، 10 سے 13 ہندسے (مثلاً 03001234567)۔",
    ru: "Phone number sirf hindson par mushtamil ho, 10 se 13 hindse (masalan 03001234567).",
  },
  cnic: {
    en: "CNIC must be exactly 13 digits, numbers only.",
    ur: "شناختی کارڈ نمبر بالکل 13 ہندسوں کا ہو، صرف ہندسے۔",
    ru: "CNIC bilkul 13 hindson ka ho, sirf hindse.",
  },
  passwordShort: {
    en: "Password must be at least 6 characters.",
    ur: "پاس ورڈ کم از کم 6 حروف کا ہو۔",
    ru: "Password kam az kam 6 huroof ka ho.",
  },
  passwordLong: {
    en: "Password can be at most 72 characters.",
    ur: "پاس ورڈ زیادہ سے زیادہ 72 حروف کا ہو۔",
    ru: "Password zyada se zyada 72 huroof ka ho.",
  },
  city: { en: "Choose your city.", ur: "اپنا شہر منتخب کریں۔", ru: "Apna shehar muntakhib karein." },
} satisfies Record<string, Text3>;

export const required: Rule = (value) => (value.trim() ? null : msg.required);

/** Letters from any script (so Urdu names work), plus spaces, dots, hyphens and apostrophes. */
export const personName: Rule = (value) => {
  const v = value.trim();
  if (!v) return msg.required;
  return v.length <= 50 && /^[\p{L}\p{M}][\p{L}\p{M}' .-]*$/u.test(v) ? null : msg.name;
};

export const email: Rule = (value) => {
  const v = value.trim();
  if (!v) return msg.required;
  // One @, something on both sides, a dot in the domain, no spaces. Real verification needs a confirmation email.
  return v.length <= 254 && /^[^\s@]+@[^\s@.]+(\.[^\s@.]+)+$/.test(v) ? null : msg.email;
};

/** Phone numbers may be typed as 0300-1234567 or +92 300 1234567; only the digits are kept. */
export const cleanPhone = (value: string) => value.replace(/[\s\-()]/g, "").replace(/^\+/, "");

export const phone: Rule = (value) => {
  if (!value.trim()) return msg.required;
  return /^\d{10,14}$/.test(cleanPhone(value)) ? null : msg.phone;
};

export const cnic: Rule = (value) => {
  if (!value.trim()) return msg.required;
  return /^\d{13}$/.test(value.trim()) ? null : msg.cnic;
};

// bcrypt only uses the first 72 bytes of a password, so longer ones would be silently cut.
export const password: Rule = (value) => {
  if (!value) return msg.required;
  if (value.length < 6) return msg.passwordShort;
  return new TextEncoder().encode(value).length <= 72 ? null : msg.passwordLong;
};

export const city: Rule = (value) => (value ? null : msg.city);
