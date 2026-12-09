"use client";

import Link from "next/link";
import LogoMark from "@/app/components/LogoMark";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { BookOpen, ClipboardCheck, LayoutDashboard, Menu, MessageCircle, Sparkles, User, X } from "lucide-react";
import { useAuth, getDisplayName } from "@/contexts/AuthContext";
import { isUrdu } from "@/lib/uiLanguage";

type LandingNavbarProps = {
  /** Shown only where passed (e.g. dashboard): appears before Login/profile on the right. */
  rightPrefix?: ReactNode;
};

type NavItem = {
  href: string;
  en: string;
  ur: string;
  icon: typeof BookOpen;
  /** Path prefixes that mark this item as the current page. */
  match: string[];
};

const NAV_ITEMS: NavItem[] = [
  { href: "/tutor", en: "Tutor", ur: "ٹیوٹر", icon: Sparkles, match: ["/tutor", "/studio", "/sparky", "/pedagogical-demo"] },
  { href: "/assessment", en: "Practice", ur: "پریکٹس", icon: ClipboardCheck, match: ["/assessment"] },
  { href: "/dashboard", en: "Dashboard", ur: "ڈیش بورڈ", icon: LayoutDashboard, match: ["/dashboard"] },
];

export function LandingNavbar({ rightPrefix }: LandingNavbarProps) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const { user, isLoggedIn, isLoading } = useAuth();
  const urdu = isUrdu((user as { preferredLanguage?: string } | null)?.preferredLanguage);

  useEffect(() => {
    setMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = overflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [menuOpen]);

  const isActive = (item: NavItem) => item.match.some((m) => pathname === m || pathname?.startsWith(`${m}/`));
  const signedIn = !isLoading && isLoggedIn && user;

  const menuLinks = [
    { href: "/", label: urdu ? "ہوم" : "Home", current: pathname === "/" },
    ...NAV_ITEMS.map((i) => ({ href: i.href, label: urdu ? i.ur : i.en, current: isActive(i) })),
    signedIn
      ? { href: "/tutor?view=chat", label: urdu ? "اسپارکی" : "Sparky", current: false }
      : { href: "/register", label: urdu ? "رجسٹر" : "Join", current: pathname === "/register" },
  ];

  const tiles = [
    { src: "/images/image2.png", href: "/tutor", en: "Lessons", ur: "اسباق" },
    { src: "/images/image3.png", href: "/tutor?view=chat", en: "Sparky", ur: "اسپارکی" },
    { src: "/images/image4.png", href: "/assessment", en: "Practice", ur: "پریکٹس" },
    { src: "/images/image1.png", href: "/dashboard", en: "Progress", ur: "پیش رفت" },
  ];

  return (
    <>
      <header className="sticky top-0 z-50 bg-[#f6f1e8]/85 backdrop-blur-md">
        <nav className="flex items-center justify-between gap-3 px-4 py-3 sm:px-8">
          <Link href="/" className="group flex shrink-0 items-center gap-2.5" aria-label="Teachus home">
            <LogoMark size={40} className="shrink-0 transition-transform duration-500 group-hover:rotate-[-8deg]" />
            <span className="leading-[0.85]" dir="ltr">
              <span className="serif block text-lg text-brand-900">Teach</span>
              <span className="display block text-lg text-brand-900">Us</span>
            </span>
          </Link>

          <div className="hidden items-center gap-8 lg:flex">
            {NAV_ITEMS.map((item) => {
              const active = isActive(item);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative py-2 text-xs font-extrabold uppercase tracking-[0.14em] text-brand-900 after:absolute after:inset-x-0 after:bottom-0 after:h-[3px] after:origin-left after:bg-spark-500 after:transition-transform after:duration-300 hover:after:scale-x-100 ${
                    active ? "after:scale-x-100" : "after:scale-x-0"
                  }`}
                >
                  {urdu ? item.ur : item.en}
                </Link>
              );
            })}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {rightPrefix ? <div className="hidden items-center gap-3 lg:flex">{rightPrefix}</div> : null}
            {signedIn ? (
              <Link href="/dashboard" className="btn-volt !py-3">
                <User className="h-4 w-4" />
                <span className="hidden max-w-[120px] truncate sm:inline">{getDisplayName(user)}</span>
              </Link>
            ) : !isLoading ? (
              <Link href="/login" className="btn-volt !py-3 whitespace-nowrap">
                {urdu ? "لاگ اِن" : "Login"}
              </Link>
            ) : (
              <div className="h-11 w-24 animate-pulse rounded-lg bg-brand-100" aria-hidden="true" />
            )}
            <button
              type="button"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border-2 border-brand-900 text-brand-900 transition hover:bg-brand-900 hover:text-spark-400"
              aria-expanded={menuOpen}
              aria-controls="site-menu"
              aria-label={urdu ? "مینو کھولیں" : "Open menu"}
              onClick={() => setMenuOpen(true)}
            >
              <Menu className="h-5 w-5" strokeWidth={2.4} />
            </button>
          </div>
        </nav>
      </header>

      {menuOpen ? (
        <div id="site-menu" className="menu-panel topo fixed inset-0 z-[80] overflow-y-auto bg-brand-900 text-[#f6f1e8]" role="dialog" aria-modal="true">
          <div className="flex justify-end px-4 py-3 sm:px-8">
            <button
              type="button"
              autoFocus
              onClick={() => setMenuOpen(false)}
              className="flex h-11 w-11 items-center justify-center rounded-lg bg-spark-400 text-brand-900"
              aria-label={urdu ? "مینو بند کریں" : "Close menu"}
            >
              <X className="h-5 w-5" strokeWidth={2.6} />
            </button>
          </div>
          <div className="grid items-center gap-10 px-5 pb-10 sm:px-10 lg:min-h-[calc(100vh-80px)] lg:grid-cols-2">
            <div className="hidden grid-cols-2 gap-4 lg:grid">
              {tiles.map((tile, i) => (
                <Link
                  key={tile.src}
                  href={tile.href}
                  onClick={() => setMenuOpen(false)}
                  className="menu-link group relative aspect-[4/3] overflow-hidden rounded-xl"
                  style={{ animationDelay: `${i * 70}ms` }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={tile.src} alt="" className="h-full w-full object-cover grayscale transition duration-700 group-hover:scale-110 group-hover:grayscale-0" />
                  <span className="display absolute bottom-3 start-3 text-2xl text-spark-400">{urdu ? tile.ur : tile.en}</span>
                </Link>
              ))}
            </div>
            <ul className="flex flex-col items-center gap-2 text-center">
              {menuLinks.map((l, i) => (
                <li key={l.href} className="menu-link" style={{ animationDelay: `${120 + i * 70}ms` }}>
                  <Link
                    href={l.href}
                    onClick={() => setMenuOpen(false)}
                    className={`display block text-5xl transition-colors hover:text-spark-400 sm:text-7xl ${
                      l.current ? "text-spark-400 line-through decoration-4" : ""
                    }`}
                  >
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      ) : null}
    </>
  );
}
