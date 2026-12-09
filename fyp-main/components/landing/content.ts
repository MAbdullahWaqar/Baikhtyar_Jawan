import type { Text3 } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";

type Item = { title: Text3; body: Text3 };

export const hero = {
  top: { en: "Multilingual Personalized", ur: "کثیر لسانی اور ذاتی نوعیت کی", ru: "Kasir-lisani aur zaati nauiyat ki" },
  accent: { en: "Vocational Training", ur: "ووکیشنل ٹریننگ", ru: "Vocational Training" },
  body: {
    en: "Personalized, multilingual training powered by Recommendation Intelligence to enhance skills, boost employability, and drive youth empowerment.",
    ur: "پرسنلائزڈ اور کثیر لسانی تربیت جو جدید ریکمینڈیشن انٹیلیجنس سے چلتی ہے تاکہ مہارتیں بہتر ہوں، روزگار کے مواقع بڑھیں اور نوجوان بااختیار بنیں۔",
    ru: "Personalized aur kasir-lisani training jo jadeed Recommendation Intelligence se chalti hai, taake maharatein behtar hon, rozgar ke mauqe barhein aur naujawan ba-ikhtiyar banein.",
  },
  cta: { en: "Get Started", ur: "شروع کریں", ru: "Shuru Karein" },
};

export const showcase = {
  alt: "Car engine maintenance",
  title: { en: "Your Future, Your Skills", ur: "آپ کا مستقبل، آپ کی مہارت", ru: "Aap ka mustaqbil, aap ki maharat" },
  body: {
    en: "Build job-ready vocational skills through practical training, smart recommendations, and personalized guidance.",
    ur: "عملی تربیت، اسمارٹ سفارشات اور ذاتی رہنمائی کے ساتھ جاب ریڈی مہارتیں حاصل کریں۔",
    ru: "Amali training, smart sifarishat aur zaati rehnumai ke saath job-ready maharatein hasil karein.",
  },
};

export const features = {
  heading: { en: "Features", ur: "خصوصیات", ru: "Khususiyat" },
  image: { src: "/images/image5.png", alt: "Robot hand reaching human hand" },
  items: [
    {
      title: { en: "Multilingual Support (Urdu & English)", ur: "کثیر لسانی سپورٹ (اردو اور انگریزی)", ru: "Kasir-lisani Support (Urdu aur English)" },
      body: {
        en: "Learn in the language you're most comfortable with, ensuring better understanding, accessibility, and an inclusive learning experience.",
        ur: "اپنی پسندیدہ زبان میں سیکھیں تاکہ بہتر سمجھ، آسان رسائی اور جامع تعلیمی تجربہ حاصل ہو۔",
        ru: "Apni pasandeeda zaban mein seekhein taake behtar samajh, aasan rasai aur jaame taleemi tajurba hasil ho.",
      },
    },
    {
      title: { en: "Personalized Content Generation", ur: "پرسنلائزڈ مواد کی تیاری", ru: "Personalized Content ki Tayyari" },
      body: {
        en: "Receive learning materials customized to your pace, progress, and preferences, helping you focus on areas that matter most.",
        ur: "اپنی رفتار، پیش رفت اور ترجیحات کے مطابق ذاتی مواد حاصل کریں تاکہ آپ اہم حصوں پر بہتر توجہ دے سکیں۔",
        ru: "Apni raftaar, pesh-raft aur tarjeehat ke mutabiq zaati material hasil karein taake aap ahem hisson par behtar tawajjo de saken.",
      },
    },
    {
      title: { en: "Automated Quizzes", ur: "خودکار کوئزز", ru: "Khudkar Quizzes" },
      body: {
        en: "Test your knowledge instantly with system-generated quizzes and assessments, providing immediate feedback to track your improvement.",
        ur: "سسٹم سے تیار کردہ کوئزز اور اسیسمنٹس کے ذریعے فوراً اپنا علم جانچیں اور فوری فیڈبیک سے اپنی بہتری کو ٹریک کریں۔",
        ru: "System se tayyar kardah quizzes aur assessments ke zariye foran apna ilm jaanchein aur foran feedback se apni behtari ko track karein.",
      },
    },
    {
      title: { en: "Subject Specific Chatbot", ur: "مضمون مخصوص چیٹ بوٹ", ru: "Mazmoon-makhsoos Chatbot" },
      body: {
        en: "Interact with an AI-powered chatbot trained in specific subjects to get accurate, intelligent guidance whenever you need it.",
        ur: "مخصوص مضامین میں تربیت یافتہ اے آئی چیٹ بوٹ سے بات کریں اور جب چاہیں درست اور ذہین رہنمائی حاصل کریں۔",
        ru: "Makhsoos mazameen mein tarbiyat yafta AI chatbot se baat karein aur jab chahein durust aur zaheen rehnumai hasil karein.",
      },
    },
    {
      title: { en: "History Saving", ur: "ہسٹری محفوظ کرنا", ru: "History Mehfooz Karna" },
      body: {
        en: "Your learning history is stored to personalize your experience, ensuring future content aligns with your evolving skills and progress.",
        ur: "آپ کی تعلیمی ہسٹری محفوظ رہتی ہے تاکہ آئندہ مواد آپ کی بڑھتی مہارت اور پیش رفت کے مطابق ہو۔",
        ru: "Aap ki taleemi history mehfooz rehti hai taake aainda material aap ki barhti maharat aur pesh-raft ke mutabiq ho.",
      },
    },
  ] satisfies Item[],
};

export const why = {
  heading: { en: "Why Choose Us", ur: "ہمیں کیوں منتخب کریں", ru: "Hamein Kyun Muntakhib Karein" },
  items: [
    {
      title: { en: "AI-Powered Learning", ur: "اے آئی سے چلنے والی تعلیم", ru: "AI se Chalne wali Taleem" },
      body: {
        en: "Harness the power of artificial intelligence for adaptive, personalized training tailored to your pace and progress. The system analyzes your performance, identifies areas for improvement, and adjusts content for clearer understanding. With AI-guided support, every learner can succeed efficiently and confidently.",
        ur: "مصنوعی ذہانت کی طاقت سے اپنی رفتار اور پیش رفت کے مطابق ذاتی تربیت حاصل کریں۔ نظام آپ کی کارکردگی کا تجزیہ کرتا ہے، بہتری کے حصے بتاتا ہے اور بہتر فہم کے لیے مواد ایڈجسٹ کرتا ہے۔ اے آئی رہنمائی کے ساتھ ہر سیکھنے والا اعتماد اور مؤثریت سے کامیاب ہو سکتا ہے۔",
        ru: "Masnooi zehanat ki taqat se apni raftaar aur pesh-raft ke mutabiq zaati training hasil karein. Nizam aap ki karkardagi ka tajziya karta hai, behtari ke hisse batata hai aur behtar fehem ke liye material adjust karta hai. AI rehnumai ke saath har seekhne wala etemad aur mouasiriyat se kamyab ho sakta hai.",
      },
    },
    {
      title: { en: "Industry-Relevant Skills", ur: "صنعت سے متعلقہ مہارتیں", ru: "Sanat se Mutaliq Maharatein" },
      body: {
        en: "Build practical, job-ready expertise through training crafted in collaboration with industry professionals. Each module reflects real workplace requirements, ensuring you gain hands-on skills that align with current market demands and prepare you to perform confidently on the job.",
        ur: "صنعتی ماہرین کے تعاون سے بنائی گئی تربیت کے ذریعے عملی اور جاب ریڈی مہارتیں حاصل کریں۔ ہر ماڈیول حقیقی کام کی ضروریات کے مطابق ہے تاکہ آپ موجودہ مارکیٹ کی طلب سے ہم آہنگ ہاتھ سے کام کی صلاحیت حاصل کریں۔",
        ru: "Sanati mahireen ke taawun se banai gayi training ke zariye amali aur job-ready maharatein hasil karein. Har module haqeeqi kaam ki zaruriyat ke mutabiq hai taake aap mojooda market ki talab se hum-ahang haath se kaam ki salahiyat hasil karein.",
      },
    },
    {
      title: { en: "Government Certified", ur: "سرکاری طور پر تصدیق شدہ", ru: "Sarkari Tor par Tasdeeq Shuda" },
      body: {
        en: "Our programs strictly follow NAVTTC and TEVTA standards, ensuring you receive training that meets nationally approved guidelines. Upon completion, you earn a credible, government-recognized certification that enhances your employability and is trusted by industries across the country.",
        ur: "ہمارے پروگرام NAVTTC اور TEVTA کے معیارات کے مطابق ہیں، جس سے آپ قومی سطح پر منظور شدہ رہنما اصولوں کے مطابق تربیت حاصل کرتے ہیں۔ تکمیل پر آپ کو معتبر، سرکاری طور پر تسلیم شدہ سرٹیفکیٹ ملتا ہے جو آپ کی ملازمت کے مواقع بڑھاتا ہے۔",
        ru: "Hamare programs NAVTTC aur TEVTA ke miyaar ke mutabiq hain, jis se aap qaumi satah par manzoor shuda usoolon ke mutabiq training hasil karte hain. Takmeel par aap ko motabar, sarkari tor par tasleem shuda certificate milta hai jo aap ke rozgar ke mauqe barhata hai.",
      },
    },
    {
      title: { en: "Job-Ready Outcomes", ur: "ملازمت کے لیے تیار نتائج", ru: "Mulazmat ke liye Tayyar Nataij" },
      body: {
        en: "Graduate fully prepared for the workforce with strong technical skills, practical experience, and recognized certification. Our training builds the confidence and competence you need to begin your career successfully or take the next step toward advancement.",
        ur: "مضبوط تکنیکی مہارت، عملی تجربے اور تسلیم شدہ سرٹیفکیشن کے ساتھ ورک فورس کے لیے مکمل طور پر تیار ہوں۔ ہماری تربیت آپ میں وہ اعتماد اور صلاحیت پیدا کرتی ہے جو کامیاب کیریئر کے آغاز اور ترقی کے لیے ضروری ہے۔",
        ru: "Mazboot technical maharat, amali tajurbe aur tasleem shuda certification ke saath workforce ke liye mukammal tor par tayyar hon. Hamari training aap mein woh etemad aur salahiyat paida karti hai jo kamyab career ke aaghaz aur taraqqi ke liye zaruri hai.",
      },
    },
  ] satisfies Item[],
};

export const testimonials = {
  heading: { en: "What Our Learners Say", ur: "ہماری سیکھنے والوں کی رائے", ru: "Hamare Seekhne walon ki Raye" },
  items: [
    {
      initial: "H",
      quote: {
        en: "“I was piecing things together from random videos. Here the units actually stack—you learn diagnostics, not just jargon.”",
        ur: "“میں یوٹیوب سے جوڑ توڑ سیکھ رہا تھا۔ یہاں یونٹس واقعی ایک دوسرے پر بنتے ہیں—مجھے ڈائیگنوسٹکس سمجھ آ گئی، صرف اصطلاحیں نہیں۔”",
        ru: "“Main YouTube se jor-tod seekh raha tha. Yahan units waqai ek doosre par bante hain—mujhe diagnostics samajh aa gayi, sirf istilahat nahin.”",
      },
      name: { en: "Hassan Raza", ur: "حسن رضا", ru: "Hassan Raza" },
      role: { en: "Lahore · Electrical trainee", ur: "لاہور · الیکٹریشن کی تربیت", ru: "Lahore · Electrician ki training" },
    },
    {
      initial: "F",
      quote: {
        en: "“Evenings were all I had. Having lessons, quizzes, and Ustaad when I got stuck in one place is what made it doable.”",
        ur: "“مجھے صرف شام کا وقت ملتا تھا۔ سبق، کوئز، اور جب میں اٹک جاتا تو استاد—سب ایک ہی جگہ ہونے کی وجہ سے یہ ممکن ہوا۔”",
        ru: "“Mujhe sirf shaam ka waqt milta tha. Sabaq, quiz, aur jab main atak jata to Ustaad—sab ek hi jagah hone ki wajah se yeh mumkin hua.”",
      },
      name: { en: "Fatima Noor", ur: "فاطمہ نور", ru: "Fatima Noor" },
      role: { en: "Islamabad · Learning alongside a day job", ur: "اسلام آباد · کام کے ساتھ سیکھنے والی", ru: "Islamabad · Kaam ke saath seekhne wali" },
    },
    {
      initial: "U",
      quote: {
        en: "“Our supervisor said the aligned training would matter in interviews. I was less shaky in my first workshop visit because I could point to modules I actually finished.”",
        ur: "“سپروائزر نے کہا کہ قومی معیار کے مطابق تیار مواد انٹرویو میں کام آئے گا۔ پہلے ورکشاپ انٹرویو پر کم گھبراہٹ تھی کیونکہ میں مکمل ماڈیول دکھا سکتا تھا۔”",
        ru: "“Supervisor ne kaha ke qaumi miyaar ke mutabiq tayyar material interview mein kaam aayega. Pehle workshop interview par kam ghabrahat thi kyunke main mukammal modules dikha sakta tha.”",
      },
      name: { en: "Usman Tariq", ur: "عثمان طارق", ru: "Usman Tariq" },
      role: { en: "Karachi · Electrician trainee", ur: "کراچی · الیکٹریشن کی تربیت", ru: "Karachi · Electrician ki training" },
    },
  ],
};

export const cta = {
  heading: { en: "Start Your Learning Journey Today", ur: "اپنا تعلیمی سفر آج ہی شروع کریں", ru: "Apna Taleemi Safar Aaj Hi Shuru Karein" },
  body: {
    en: `Join thousands of learners building in-demand vocational skills with ${BRAND.name}.`,
    ur: `ہزاروں سیکھنے والوں میں شامل ہوں جو ${BRAND.name} کے ساتھ مطلوبہ ووکیشنل مہارتیں سیکھ رہے ہیں۔`,
    ru: `Hazaron seekhne walon mein shamil hon jo ${BRAND.name} ke saath matloobah vocational maharatein seekh rahe hain.`,
  },
  button: { en: "Get Started", ur: "شروع کریں", ru: "Shuru Karein" },
};

export const faq = {
  heading: { en: "Frequently Asked Questions", ur: "اکثر پوچھے گئے سوالات", ru: "Aksar Pooche Jane wale Sawalat" },
  items: [
    {
      q: { en: "Is the training beginner friendly?", ur: "کیا یہ تربیت نئے سیکھنے والوں کے لیے موزوں ہے؟", ru: "Kya yeh training naye seekhne walon ke liye mauzoon hai?" },
      a: {
        en: "Yes, all lessons are designed for complete beginners with step-by-step guidance.",
        ur: "جی ہاں، تمام اسباق مکمل ابتدائی طلبہ کے لیے مرحلہ وار رہنمائی کے ساتھ تیار کیے گئے ہیں۔",
        ru: "Ji haan, tamam sabaq mukammal ibtidai talba ke liye marhala-war rehnumai ke saath tayyar kiye gaye hain.",
      },
    },
    {
      q: { en: "Do I get a certificate?", ur: "کیا مجھے سرٹیفکیٹ ملے گا؟", ru: "Kya mujhe certificate milega?" },
      a: {
        en: "Yes, completing the training provides government-recognized certification through NAVTTC & TEVTA.",
        ur: "جی ہاں، تربیت مکمل کرنے پر NAVTTC اور TEVTA کے ذریعے سرکاری طور پر تسلیم شدہ سرٹیفکیٹ ملتا ہے۔",
        ru: "Ji haan, training mukammal karne par NAVTTC aur TEVTA ke zariye sarkari tor par tasleem shuda certificate milta hai.",
      },
    },
    {
      q: { en: "Is the learning self-paced?", ur: "کیا سیکھنا اپنی رفتار کے مطابق ہے؟", ru: "Kya seekhna apni raftaar ke mutabiq hai?" },
      a: {
        en: "Yes, you can learn anytime at your own pace with AI-personalized support.",
        ur: "جی ہاں، آپ AI پرسنلائزڈ سپورٹ کے ساتھ اپنی رفتار کے مطابق کسی بھی وقت سیکھ سکتے ہیں۔",
        ru: "Ji haan, aap AI personalized support ke saath apni raftaar ke mutabiq kisi bhi waqt seekh sakte hain.",
      },
    },
    {
      q: { en: "Do I need prior technical knowledge?", ur: "کیا پہلے سے تکنیکی علم ضروری ہے؟", ru: "Kya pehle se technical ilm zaruri hai?" },
      a: {
        en: "No, the training starts from the basics and gradually moves to advanced skills.",
        ur: "نہیں، تربیت بنیادی سطح سے شروع ہو کر بتدریج اعلیٰ مہارتوں تک لے جاتی ہے۔",
        ru: "Nahin, training bunyadi satah se shuru ho kar bil-tadreej aala maharaton tak le jati hai.",
      },
    },
  ],
};
