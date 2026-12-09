import type { Text3 } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";

export type NavItem = {
  href: string;
  label: Text3;
  /** Path prefixes that mark the item as the current page. */
  match: string[];
  image?: string;
};

export const NAV_ITEMS: NavItem[] = [
  { href: "/sparky", label: BRAND.chatWithTutor, match: ["/sparky"], image: "/images/image3.png" },
  { href: "/assessment", label: { en: "Automated Assessment", ur: "خودکار اسیسمنٹ", ru: "Khudkar Assessment" }, match: ["/assessment"], image: "/images/image4.png" },
  { href: "/dashboard", label: { en: "User Dashboard", ur: "یوزر ڈیش بورڈ", ru: "User Dashboard" }, match: ["/dashboard"], image: "/images/image2.png" },
];

export const FOOTER_LINKS: { href: string; label: Text3 }[] = [
  { href: "/dashboard", label: { en: "User Dashboard", ur: "یوزر ڈیش بورڈ", ru: "User Dashboard" } },
  { href: "/assessment", label: { en: "Automated Assessment", ur: "خودکار اسیسمنٹ", ru: "Khudkar Assessment" } },
  { href: "/sparky", label: BRAND.chatWithTutor },
];

export const CONTACT = {
  email: "support@automaahir.com",
  address: { en: "Islamabad, Pakistan", ur: "اسلام آباد، پاکستان", ru: "Islamabad, Pakistan" } satisfies Text3,
};
