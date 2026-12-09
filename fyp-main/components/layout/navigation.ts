import type { Bilingual } from "@/hooks/useLanguage";

export type NavItem = {
  href: string;
  label: Bilingual;
  /** Path prefixes that mark the item as the current page. */
  match: string[];
  image?: string;
};

export const NAV_ITEMS: NavItem[] = [
  { href: "/pedagogical-demo", label: { en: "Guided Lessons", ur: "رہنمائی شدہ اسباق" }, match: ["/pedagogical-demo"], image: "/images/image1.png" },
  { href: "/sparky", label: { en: "AI Tutor Chat", ur: "اے آئی ٹیوٹر چیٹ" }, match: ["/sparky"], image: "/images/image3.png" },
  { href: "/assessment", label: { en: "Automated Assessment", ur: "خودکار اسیسمنٹ" }, match: ["/assessment"], image: "/images/image4.png" },
  { href: "/#explore-courses", label: { en: "Courses", ur: "کورسز" }, match: ["/course1", "/course2", "/course3"], image: "/images/image2.png" },
  { href: "/dashboard", label: { en: "User Dashboard", ur: "یوزر ڈیش بورڈ" }, match: ["/dashboard"] },
];

export const FOOTER_LINKS: { href: string; label: string }[] = [
  { href: "/#explore-courses", label: "Courses" },
  { href: "/dashboard", label: "User Dashboard" },
  { href: "/assessment", label: "Automated Assessment" },
  { href: "/sparky", label: "AI Tutor Chat" },
];

export const CONTACT = {
  email: "support@automaahir.com",
  phone: "+92 300 1234567",
  phoneHref: "tel:+923001234567",
  address: "Islamabad, Pakistan",
};
