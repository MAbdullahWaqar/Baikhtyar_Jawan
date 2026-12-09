import type { Bilingual } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";

type Item = { title: Bilingual; body: Bilingual };

export const hero = {
  top: { en: "Multilingual Personalized", ur: "کثیر لسانی اور ذاتی نوعیت کی" },
  accent: { en: "Vocational Training", ur: "ووکیشنل ٹریننگ" },
  body: {
    en: "Personalized, multilingual training powered by Recommendation Intelligence to enhance skills, boost employability, and drive youth empowerment.",
    ur: "پرسنلائزڈ اور کثیر لسانی تربیت جو جدید ریکمینڈیشن انٹیلیجنس سے چلتی ہے تاکہ مہارتیں بہتر ہوں، روزگار کے مواقع بڑھیں اور نوجوان بااختیار بنیں۔",
  },
  cta: { en: "Get Started", ur: "شروع کریں" },
};

export const showcase = {
  alt: "Car engine maintenance",
  title: { en: "Your Future, Your Skills", ur: "آپ کا مستقبل، آپ کی مہارت" },
  body: {
    en: "Build job-ready vocational skills through practical training, smart recommendations, and personalized guidance.",
    ur: "عملی تربیت، اسمارٹ سفارشات اور ذاتی رہنمائی کے ساتھ جاب ریڈی مہارتیں حاصل کریں۔",
  },
};

export const courses = {
  heading: { en: "Explore Courses", ur: "کورسز دریافت کریں" },
  items: [
    {
      href: "/course1",
      image: "/images/image2.png",
      name: "Course 1",
      duration: { en: "Duration: 3 Months", ur: "دورانیہ: 3 ماہ" },
      body: {
        en: "Gain practical, hands-on experience as an entry-level helper. This course focuses on skill-based learning to strengthen your technical foundations and prepare you for real-world tasks with confidence.",
        ur: "ابتدائی سطح پر عملی تجربہ حاصل کریں۔ یہ کورس مہارت پر مبنی سیکھنے کے ذریعے آپ کی تکنیکی بنیاد مضبوط کرتا ہے اور حقیقی دنیا کے کاموں کے لیے اعتماد کے ساتھ تیار کرتا ہے۔",
      },
    },
    {
      href: "/course2",
      image: "/images/image3.png",
      name: "Course 2",
      duration: { en: "Duration: 6 Months", ur: "دورانیہ: 6 ماہ" },
      body: {
        en: "Develop hands-on expertise through practical, skill-based training. This course helps you strengthen your technical foundation and gain real-world experience as an electrician.",
        ur: "عملی اور مہارت پر مبنی تربیت کے ذریعے مہارت پیدا کریں۔ یہ کورس آپ کی تکنیکی بنیاد مضبوط کرتا ہے اور بطور الیکٹریشن حقیقی دنیا کا تجربہ فراہم کرتا ہے۔",
      },
    },
    {
      href: "/course3",
      image: "/images/image4.png",
      name: "Course 3",
      duration: { en: "Duration: 12 Months", ur: "دورانیہ: 12 ماہ" },
      body: {
        en: "Gain mastery in advanced auto electrics with immersive, industry-focused, skill-based training. This course equips you with practical expertise to excel in professional automotive environments.",
        ur: "اعلیٰ آٹو الیکٹرکس میں صنعت پر مبنی اور عملی تربیت کے ذریعے مہارت حاصل کریں۔ یہ کورس آپ کو پیشہ ورانہ آٹوموٹیو ماحول میں کامیابی کے لیے مضبوط عملی قابلیت دیتا ہے۔",
      },
    },
  ],
};

export const features = {
  heading: { en: "Features", ur: "خصوصیات" },
  image: { src: "/images/image5.png", alt: "Robot hand reaching human hand" },
  items: [
    {
      title: { en: "Multilingual Support (Urdu & English)", ur: "کثیر لسانی سپورٹ (اردو اور انگریزی)" },
      body: {
        en: "Learn in the language you're most comfortable with, ensuring better understanding, accessibility, and an inclusive learning experience.",
        ur: "اپنی پسندیدہ زبان میں سیکھیں تاکہ بہتر سمجھ، آسان رسائی اور جامع تعلیمی تجربہ حاصل ہو۔",
      },
    },
    {
      title: { en: "Personalized Content Generation", ur: "پرسنلائزڈ مواد کی تیاری" },
      body: {
        en: "Receive learning materials customized to your pace, progress, and preferences, helping you focus on areas that matter most.",
        ur: "اپنی رفتار، پیش رفت اور ترجیحات کے مطابق ذاتی مواد حاصل کریں تاکہ آپ اہم حصوں پر بہتر توجہ دے سکیں۔",
      },
    },
    {
      title: { en: "Automated Quizzes", ur: "خودکار کوئزز" },
      body: {
        en: "Test your knowledge instantly with system-generated quizzes and assessments, providing immediate feedback to track your improvement.",
        ur: "سسٹم سے تیار کردہ کوئزز اور اسیسمنٹس کے ذریعے فوراً اپنا علم جانچیں اور فوری فیڈبیک سے اپنی بہتری کو ٹریک کریں۔",
      },
    },
    {
      title: { en: "Subject Specific Chatbot", ur: "مضمون مخصوص چیٹ بوٹ" },
      body: {
        en: "Interact with an AI-powered chatbot trained in specific subjects to get accurate, intelligent guidance whenever you need it.",
        ur: "مخصوص مضامین میں تربیت یافتہ اے آئی چیٹ بوٹ سے بات کریں اور جب چاہیں درست اور ذہین رہنمائی حاصل کریں۔",
      },
    },
    {
      title: { en: "History Saving", ur: "ہسٹری محفوظ کرنا" },
      body: {
        en: "Your learning history is stored to personalize your experience, ensuring future content aligns with your evolving skills and progress.",
        ur: "آپ کی تعلیمی ہسٹری محفوظ رہتی ہے تاکہ آئندہ مواد آپ کی بڑھتی مہارت اور پیش رفت کے مطابق ہو۔",
      },
    },
  ] satisfies Item[],
};

export const why = {
  heading: { en: "Why Choose Us", ur: "ہمیں کیوں منتخب کریں" },
  items: [
    {
      title: { en: "AI-Powered Learning", ur: "اے آئی سے چلنے والی تعلیم" },
      body: {
        en: "Harness the power of artificial intelligence for adaptive, personalized training tailored to your pace and progress. The system analyzes your performance, identifies areas for improvement, and adjusts content for clearer understanding. With AI-guided support, every learner can succeed efficiently and confidently.",
        ur: "مصنوعی ذہانت کی طاقت سے اپنی رفتار اور پیش رفت کے مطابق ذاتی تربیت حاصل کریں۔ نظام آپ کی کارکردگی کا تجزیہ کرتا ہے، بہتری کے حصے بتاتا ہے اور بہتر فہم کے لیے مواد ایڈجسٹ کرتا ہے۔ اے آئی رہنمائی کے ساتھ ہر سیکھنے والا اعتماد اور مؤثریت سے کامیاب ہو سکتا ہے۔",
      },
    },
    {
      title: { en: "Industry-Relevant Skills", ur: "صنعت سے متعلقہ مہارتیں" },
      body: {
        en: "Build practical, job-ready expertise through courses crafted in collaboration with industry professionals. Each module reflects real workplace requirements, ensuring you gain hands-on skills that align with current market demands and prepare you to perform confidently on the job.",
        ur: "صنعتی ماہرین کے تعاون سے بنائے گئے کورسز کے ذریعے عملی اور جاب ریڈی مہارتیں حاصل کریں۔ ہر ماڈیول حقیقی کام کی ضروریات کے مطابق ہے تاکہ آپ موجودہ مارکیٹ کی طلب سے ہم آہنگ ہاتھ سے کام کی صلاحیت حاصل کریں۔",
      },
    },
    {
      title: { en: "Government Certified", ur: "سرکاری طور پر تصدیق شدہ" },
      body: {
        en: "Our programs strictly follow NAVTTC and TEVTA standards, ensuring you receive training that meets nationally approved guidelines. Upon completion, you earn a credible, government-recognized certification that enhances your employability and is trusted by industries across the country.",
        ur: "ہمارے پروگرام NAVTTC اور TEVTA کے معیارات کے مطابق ہیں، جس سے آپ قومی سطح پر منظور شدہ رہنما اصولوں کے مطابق تربیت حاصل کرتے ہیں۔ تکمیل پر آپ کو معتبر، سرکاری طور پر تسلیم شدہ سرٹیفکیٹ ملتا ہے جو آپ کی ملازمت کے مواقع بڑھاتا ہے۔",
      },
    },
    {
      title: { en: "Job-Ready Outcomes", ur: "ملازمت کے لیے تیار نتائج" },
      body: {
        en: "Graduate fully prepared for the workforce with strong technical skills, practical experience, and recognized certification. Our training builds the confidence and competence you need to begin your career successfully or take the next step toward advancement.",
        ur: "مضبوط تکنیکی مہارت، عملی تجربے اور تسلیم شدہ سرٹیفکیشن کے ساتھ ورک فورس کے لیے مکمل طور پر تیار ہوں۔ ہماری تربیت آپ میں وہ اعتماد اور صلاحیت پیدا کرتی ہے جو کامیاب کیریئر کے آغاز اور ترقی کے لیے ضروری ہے۔",
      },
    },
  ] satisfies Item[],
};

export const testimonials = {
  heading: { en: "What Our Learners Say", ur: "ہماری سیکھنے والوں کی رائے" },
  items: [
    {
      initial: "H",
      quote: {
        en: "“I was piecing things together from random videos. Here the units actually stack—you learn diagnostics, not just jargon.”",
        ur: "“میں یوٹیوب سے جوڑ توڑ سیکھ رہا تھا۔ یہاں یونٹس واقعی ایک دوسرے پر بنتے ہیں—مجھے ڈائیگنوسٹکس سمجھ آ گئی، صرف اصطلاحیں نہیں۔”",
      },
      name: { en: "Hassan Raza", ur: "حسن رضا" },
      role: { en: "Lahore · Electrical trainee", ur: "لاہور · الیکٹریشن کی تربیت" },
    },
    {
      initial: "F",
      quote: {
        en: "“Evenings were all I had. Having lessons, quizzes, and an AI tutor when I got stuck in one place is what made it doable.”",
        ur: "“مجھے صرف شام کا وقت ملتا تھا۔ سبق، کوئز، اور جب میں اٹک جاتا تو اے آئی ٹیوٹر—سب ایک ہی جگہ ہونے کی وجہ سے یہ ممکن ہوا۔”",
      },
      name: { en: "Fatima Noor", ur: "فاطمہ نور" },
      role: { en: "Islamabad · Learning alongside a day job", ur: "اسلام آباد · کام کے ساتھ سیکھنے والی" },
    },
    {
      initial: "U",
      quote: {
        en: "“Our supervisor said the aligned coursework would matter in interviews. I was less shaky in my first workshop visit because I could point to modules I actually finished.”",
        ur: "“سپروائزر نے کہا کہ قومی معیار کے مطابق تیار مواد انٹرویو میں کام آئے گا۔ پہلے ورکشاپ انٹرویو پر کم گھبراہٹ تھی کیونکہ میں مکمل ماڈیول دکھا سکتا تھا۔”",
      },
      name: { en: "Usman Tariq", ur: "عثمان طارق" },
      role: { en: "Karachi · Completed Course 2", ur: "کراچی · کورس 2 مکمل" },
    },
  ],
};

export const cta = {
  heading: { en: "Start Your Learning Journey Today", ur: "اپنا تعلیمی سفر آج ہی شروع کریں" },
  body: {
    en: `Join thousands of learners building in-demand vocational skills with ${BRAND.name}.`,
    ur: `ہزاروں سیکھنے والوں میں شامل ہوں جو ${BRAND.name} کے ساتھ مطلوبہ ووکیشنل مہارتیں سیکھ رہے ہیں۔`,
  },
  button: { en: "Get Started", ur: "شروع کریں" },
};

export const faq = {
  heading: { en: "Frequently Asked Questions", ur: "اکثر پوچھے گئے سوالات" },
  items: [
    {
      q: { en: "Are the courses beginner friendly?", ur: "کیا یہ کورسز نئے سیکھنے والوں کے لیے موزوں ہیں؟" },
      a: {
        en: "Yes, all courses are designed for complete beginners with step-by-step guidance.",
        ur: "جی ہاں، تمام کورسز مکمل ابتدائی طلبہ کے لیے مرحلہ وار رہنمائی کے ساتھ تیار کیے گئے ہیں۔",
      },
    },
    {
      q: { en: "Do I get a certificate?", ur: "کیا مجھے سرٹیفکیٹ ملے گا؟" },
      a: {
        en: "Yes, all courses provide government-recognized certification through NAVTTC & TEVTA.",
        ur: "جی ہاں، تمام کورسز NAVTTC اور TEVTA کے ذریعے سرکاری طور پر تسلیم شدہ سرٹیفکیٹ فراہم کرتے ہیں۔",
      },
    },
    {
      q: { en: "Is the learning self-paced?", ur: "کیا سیکھنا اپنی رفتار کے مطابق ہے؟" },
      a: {
        en: "Yes, you can learn anytime at your own pace with AI-personalized support.",
        ur: "جی ہاں، آپ AI پرسنلائزڈ سپورٹ کے ساتھ اپنی رفتار کے مطابق کسی بھی وقت سیکھ سکتے ہیں۔",
      },
    },
    {
      q: { en: "Do I need prior technical knowledge?", ur: "کیا پہلے سے تکنیکی علم ضروری ہے؟" },
      a: {
        en: "No, all courses start from basics and gradually move to advanced skills.",
        ur: "نہیں، تمام کورسز بنیادی سطح سے شروع ہو کر بتدریج اعلیٰ مہارتوں تک لے جاتے ہیں۔",
      },
    },
  ],
};
