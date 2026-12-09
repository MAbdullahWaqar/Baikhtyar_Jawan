import type { Text3 } from "@/lib/i18n/text";
import type { RegisterValues } from "@/lib/validation/registerForm";

/**
 * The backend answers failures with a stable `code` (and the `field` it belongs to). Here each
 * code gets text in all three languages, so what people read always follows the site language.
 */
export type ServerErrorInfo = { field?: keyof RegisterValues; text: Text3 };

const EMAIL_CHECK: Text3 = {
  en: "Enter a valid email address, like name@example.com.",
  ur: "درست ای میل ایڈریس لکھیں، جیسے name@example.com۔",
  ru: "Durust email address likhein, jaise name@example.com.",
};

export const SERVER_ERRORS: Record<string, ServerErrorInfo> = {
  email_taken: {
    field: "email",
    text: { en: "An account with this email already exists.", ur: "اس ای میل سے اکاؤنٹ پہلے سے موجود ہے۔", ru: "Is email se account pehle se mojood hai." },
  },
  cnic_taken: {
    field: "cnic",
    text: { en: "An account with this CNIC already exists.", ur: "اس شناختی کارڈ نمبر سے اکاؤنٹ پہلے سے موجود ہے۔", ru: "Is CNIC number se account pehle se mojood hai." },
  },
  phone_taken: {
    field: "phone",
    text: { en: "An account with this phone number already exists.", ur: "اس فون نمبر سے اکاؤنٹ پہلے سے موجود ہے۔", ru: "Is phone number se account pehle se mojood hai." },
  },
  invalid_email: { field: "email", text: EMAIL_CHECK },
  invalid_phone: {
    field: "phone",
    text: {
      en: "Phone number must be numbers only, 10 to 13 digits (for example 03001234567).",
      ur: "فون نمبر صرف ہندسوں پر مشتمل ہو، 10 سے 13 ہندسے (مثلاً 03001234567)۔",
      ru: "Phone number sirf hindson par mushtamil ho, 10 se 13 hindse (masalan 03001234567).",
    },
  },
  invalid_cnic: {
    field: "cnic",
    text: { en: "Enter a real 13-digit CNIC, numbers only.", ur: "13 ہندسوں کا درست شناختی کارڈ نمبر لکھیں، صرف ہندسے۔", ru: "13 hindson ka durust CNIC likhein, sirf hindse." },
  },
  invalid_name: {
    text: { en: "Use letters only for your name. Spaces, - and ' are fine.", ur: "نام میں صرف حروف استعمال کریں۔ خالی جگہ، - اور ' ٹھیک ہیں۔", ru: "Naam mein sirf huroof istemal karein. Space, - aur ' theek hain." },
  },
  invalid_city: { field: "city", text: { en: "Choose your city from the list.", ur: "فہرست میں سے اپنا شہر منتخب کریں۔", ru: "Fehrist mein se apna shehar muntakhib karein." } },
  password_too_short: { field: "password", text: { en: "Password must be at least 6 characters.", ur: "پاس ورڈ کم از کم 6 حروف کا ہو۔", ru: "Password kam az kam 6 huroof ka ho." } },
  password_too_long: { field: "password", text: { en: "Password can be at most 72 characters.", ur: "پاس ورڈ زیادہ سے زیادہ 72 حروف کا ہو۔", ru: "Password zyada se zyada 72 huroof ka ho." } },
  password_guessable: {
    field: "password",
    text: { en: "Choose a password that is not your email, phone or CNIC.", ur: "ایسا پاس ورڈ چنیں جو آپ کی ای میل، فون یا شناختی کارڈ نمبر نہ ہو۔", ru: "Aisa password chunein jo aap ki email, phone ya CNIC na ho." },
  },
  missing_field: { text: { en: "Please fill in every field.", ur: "براہ کرم تمام خانے پُر کریں۔", ru: "Baraye meherbani tamam khane pur karein." } },
  invalid_credentials: { text: { en: "Invalid email or password.", ur: "ای میل یا پاس ورڈ درست نہیں۔", ru: "Email ya password durust nahin." } },
  email_not_verified: {
    text: {
      en: "Please verify your email address before signing in. Check your inbox for the link.",
      ur: "لاگ اِن سے پہلے اپنا ای میل ایڈریس تصدیق کریں۔ لنک کے لیے اپنا ان باکس دیکھیں۔",
      ru: "Login se pehle apna email address tasdeeq karein. Link ke liye apna inbox dekhein.",
    },
  },
  invalid_token: {
    text: { en: "This verification link is invalid or has expired.", ur: "یہ تصدیقی لنک غلط ہے یا اس کی مدت ختم ہو چکی ہے۔", ru: "Yeh tasdeeqi link ghalat hai ya is ki muddat khatam ho chuki hai." },
  },
  invalid_payload: { text: { en: "Something was not filled in correctly.", ur: "کوئی معلومات درست طریقے سے نہیں بھری گئیں۔", ru: "Koi maloomat durust tareeqe se nahin bhari gayin." } },
};

/** Text for "too many attempts", with how long to wait. */
export function tooManyAttempts(retryAfterSeconds: number | undefined): Text3 {
  const minutes = Math.max(1, Math.ceil((retryAfterSeconds ?? 60) / 60));
  return {
    en: `Too many attempts. Please try again in about ${minutes} minute${minutes === 1 ? "" : "s"}.`,
    ur: `بہت زیادہ کوششیں۔ براہ کرم تقریباً ${minutes} منٹ بعد دوبارہ کوشش کریں۔`,
    ru: `Bohat zyada koshishein. Baraye meherbani taqreeban ${minutes} minute baad dobara koshish karein.`,
  };
}
