import type { UILanguage } from "@/lib/uiLanguage";
import { BRAND } from "@/lib/brand";

export const wordLimit = 400;
export const characterLimit = 6000;
export const languageOptions = {
  english: "English",
  urdu: "اردو",
  roman_urdu: "Roman Urdu",
} satisfies Record<UILanguage, string>;

export type Step = 1 | 2 | 3;
export type TeachingStyle = "step_by_step" | "worked_examples" | "diagrams" | "videos" | "hands_on" | "no_preference";
export type StartingPoint = "beginner" | "intermediate" | "advanced" | "unsure";
export type Draft = {
  preferredLanguage: UILanguage;
  teachingStyle: TeachingStyle | "";
  startingPoint: StartingPoint | "";
  experience: string;
  learningDetails: string;
  step: Step;
};

type OnboardingCopy = {
  title: string;
  intro: string;
  language: string;
  languageHint: string;
  stages: [string, string, string];
  teachingStyle: string;
  teachingStyles: Record<TeachingStyle, string>;
  startingPoint: string;
  startingPoints: Record<StartingPoint, string>;
  startingHint: string;
  choose: string;
  experience: string;
  experienceExample: string;
  learningDetails: string;
  learningHint: string;
  learningExample: string;
  wordCount: (count: number) => string;
  signOut: string;
  back: string;
  next: string;
  finish: string;
  loading: string;
  waiting: string;
  processingTitle: string;
  processingHint: string;
  failedTitle: string;
  failedHint: string;
  retry: string;
  required: string;
  tooLong: string;
  unavailable: string;
  translationFailed: string;
};

export const onboardingCopy: Record<UILanguage, OnboardingCopy> = {
  english: {
    title: "Set up your learning profile",
    intro: `Tell us how you learn so ${BRAND.name} can tailor your first lesson and your AI tutor's replies.`,
    language: "Which language would you like to learn in?",
    languageHint: "This sets the language for this form and your tutor’s replies.",
    stages: ["Language and teaching style", "Your starting point", "Goals, strengths, and difficulties"],
    teachingStyle: "How do you prefer to learn?",
    teachingStyles: {
      step_by_step: "Step-by-step explanations",
      worked_examples: "Worked examples",
      diagrams: "Diagrams and visuals",
      videos: "Video demonstrations",
      hands_on: "Hands-on practice",
      no_preference: "No preference",
    },
    startingPoint: "How would you describe your current level?",
    startingPoints: { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced", unsure: "Not sure yet" },
    startingHint: "This helps set your starting lesson and quiz difficulty.",
    choose: "Choose an option",
    experience: "Relevant experience (optional)",
    experienceExample: "For example, I studied basic electrical theory and helped test batteries at a workshop.",
    learningDetails: "What do you want to learn, what can you already do, and where do you need help?",
    learningHint: "Describe any of the three in your own words. It’s okay to say you’re still exploring.",
    learningExample: "I want to diagnose charging faults. I can use a multimeter. I need help reading wiring diagrams.",
    wordCount: (count) => `${count} of ${wordLimit} words`,
    signOut: "Sign out",
    back: "Back",
    next: "Continue",
    finish: "Finish setup",
    loading: "Loading your profile…",
    waiting: "Saving your answers…",
    processingTitle: "Preparing your learning profile",
    processingHint: "Your answers are saved. You can stay here or return later to continue.",
    failedTitle: "Profile setup needs another try",
    failedHint: "Your answers are saved. Try preparing your profile again.",
    retry: "Try again",
    required: "Complete the required answer to continue.",
    tooLong: `Keep each written answer to ${wordLimit} words and ${characterLimit} characters.`,
    unavailable: "Profile setup is temporarily unavailable. Try again.",
    translationFailed: "We couldn’t prepare your written answers. Try again.",
  },
  urdu: {
    title: "اپنا تعلیمی پروفائل بنائیں",
    intro: `بتائیں کہ آپ کیسے سیکھتے ہیں تاکہ ${BRAND.name} آپ کے پہلے سبق اور اے آئی ٹیوٹر کے جوابات کو آپ کے مطابق بنا سکے۔`,
    language: "آپ کس زبان میں سیکھنا چاہتے ہیں؟",
    languageHint: "یہ زبان اس فارم اور آپ کے ٹیوٹر کے جوابات کے لیے استعمال ہوگی۔",
    stages: ["زبان اور سیکھنے کا طریقہ", "آپ کی موجودہ سطح", "اہداف، مہارتیں اور مشکلات"],
    teachingStyle: "آپ کس طریقے سے سیکھنا پسند کرتے ہیں؟",
    teachingStyles: {
      step_by_step: "مرحلہ وار وضاحت",
      worked_examples: "حل شدہ مثالیں",
      diagrams: "خاکے اور تصویری مثالیں",
      videos: "ویڈیو میں عملی مظاہرہ",
      hands_on: "خود کر کے سیکھنا",
      no_preference: "کوئی خاص ترجیح نہیں",
    },
    startingPoint: "آپ اپنی موجودہ سطح کو کیسے بیان کریں گے؟",
    startingPoints: { beginner: "ابتدائی", intermediate: "درمیانی", advanced: "اعلیٰ", unsure: "ابھی یقین نہیں" },
    startingHint: "اس سے ابتدائی اسباق اور کوئز کی مشکل طے کرنے میں مدد ملے گی۔",
    choose: "ایک اختیار منتخب کریں",
    experience: "متعلقہ تجربہ (اختیاری)",
    experienceExample: "مثلاً، میں نے بجلی کے بنیادی اصول پڑھے ہیں اور ورکشاپ میں بیٹریاں جانچنے میں مدد کی ہے۔",
    learningDetails: "آپ کیا سیکھنا چاہتے ہیں، کیا کرنا آتا ہے، اور کہاں مدد چاہیے؟",
    learningHint: "ان میں سے کسی بھی بات کو اپنے الفاظ میں لکھیں۔ اگر ابھی فیصلہ نہیں کیا تو یہ بھی بتا سکتے ہیں۔",
    learningExample: "میرا مقصد چارجنگ کی خرابیوں کی تشخیص سیکھنا ہے۔ مجھے ملٹی میٹر استعمال کرنا آتا ہے۔ وائرنگ ڈایاگرام پڑھنے میں مدد چاہیے۔",
    wordCount: (count) => `${wordLimit} میں سے ${count} الفاظ`,
    signOut: "سائن آؤٹ",
    back: "واپس",
    next: "آگے بڑھیں",
    finish: "پروفائل مکمل کریں",
    loading: "آپ کا پروفائل لوڈ ہو رہا ہے…",
    waiting: "آپ کے جوابات محفوظ کیے جا رہے ہیں…",
    processingTitle: "آپ کا تعلیمی پروفائل تیار کیا جا رہا ہے",
    processingHint: "آپ کے جوابات محفوظ ہیں۔ آپ یہاں انتظار کر سکتے ہیں یا بعد میں واپس آ سکتے ہیں۔",
    failedTitle: "پروفائل بنانے کی دوبارہ کوشش کریں",
    failedHint: "آپ کے جوابات محفوظ ہیں۔ اپنا پروفائل دوبارہ تیار کریں۔",
    retry: "دوبارہ کوشش کریں",
    required: "آگے بڑھنے کے لیے لازمی جواب مکمل کریں۔",
    tooLong: `ہر تحریری جواب ${wordLimit} الفاظ اور ${characterLimit} حروف تک محدود رکھیں۔`,
    unavailable: "پروفائل فی الحال تیار نہیں ہو سکا۔ دوبارہ کوشش کریں۔",
    translationFailed: "تحریری جوابات تیار نہیں ہو سکے۔ دوبارہ کوشش کریں۔",
  },
  roman_urdu: {
    title: "Apna learning profile banayein",
    intro: `Batayein aap kaise seekhte hain, taake ${BRAND.name} pehla sabaq aur AI tutor ke jawab aap ke mutabiq de sake.`,
    language: "Aap kis zaban mein seekhna chahte hain?",
    languageHint: "Yehi zaban is form aur tutor ke jawabon mein istemal hogi.",
    stages: ["Zaban aur seekhne ka tareeqa", "Aap ki maujooda level", "Maqsad, maharat aur mushkilaat"],
    teachingStyle: "Aap kis tareeqe se seekhna pasand karte hain?",
    teachingStyles: {
      step_by_step: "Qadam ba qadam samjhayein",
      worked_examples: "Hal ki hui misaalein",
      diagrams: "Diagram aur tasveeron se",
      videos: "Video mein amli muzahira",
      hands_on: "Khud kar ke seekhna",
      no_preference: "Koi khaas pasand nahi",
    },
    startingPoint: "Aap apni maujooda level kaise batayenge?",
    startingPoints: { beginner: "Beginner", intermediate: "Intermediate", advanced: "Advanced", unsure: "Abhi yaqeen nahi" },
    startingHint: "Is se shuruati sabaq aur quiz ki mushkil tay karne mein madad milegi.",
    choose: "Ek option chunein",
    experience: "Mutaliq tajurba (ikhtiyari)",
    experienceExample: "Misaal ke taur par, main ne bijli ke bunyadi usool parhe hain aur workshop mein batteries test karne mein madad ki hai.",
    learningDetails: "Aap kya seekhna chahte hain, kya karna aata hai, aur kahan madad chahiye?",
    learningHint: "In mein se kisi bhi baat ko apne alfaaz mein likhein. Agar abhi tay nahi kiya to yeh bhi bata sakte hain.",
    learningExample: "Main charging faults ki tashkhees seekhna chahta hoon. Mujhe multimeter istemal karna aata hai. Wiring diagram parhne mein madad chahiye.",
    wordCount: (count) => `${wordLimit} mein se ${count} alfaaz`,
    signOut: "Sign out karein",
    back: "Wapas",
    next: "Aage barhein",
    finish: "Profile mukammal karein",
    loading: "Aap ka profile load ho raha hai…",
    waiting: "Aap ke jawab save ho rahe hain…",
    processingTitle: "Aap ka learning profile tayyar ho raha hai",
    processingHint: "Aap ke jawab save hain. Aap yahan intezar kar sakte hain ya baad mein wapas aa sakte hain.",
    failedTitle: "Profile banane ki dobara koshish karein",
    failedHint: "Aap ke jawab save hain. Apna profile dobara tayyar karein.",
    retry: "Dobara koshish karein",
    required: "Aage barhne ke liye zaroori jawab mukammal karein.",
    tooLong: `Har likha hua jawab ${wordLimit} alfaaz aur ${characterLimit} characters tak rakhein.`,
    unavailable: "Filhal profile tayyar nahi ho saka. Dobara koshish karein.",
    translationFailed: "Likhe hue jawab tayyar nahi ho sake. Dobara koshish karein.",
  },
};
