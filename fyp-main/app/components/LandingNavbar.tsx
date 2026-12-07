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
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);

  const isActive = (item: NavItem) => item.match.some((m) => pathname === m || pathname?.startsWith(`${m}/`));

  return (
    <header className="sticky top-0 z-50 border-b border-stone-200/80 bg-white/90 backdrop-blur-md">
      <nav className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-3 sm:px-8">
        <div className="flex min-w-0 flex-1 items-center gap-6 lg:gap-10">
          <Link href="/" className="group flex shrink-0 items-center gap-2.5" aria-label="Teachus home">
            <LogoMark size={38} className="shrink-0 drop-shadow-sm transition-transform duration-300 group-hover:scale-105" />
            <span className="text-lg font-bold tracking-tight text-brand-900">Teachus</span>
          </Link>

          <div className="hidden items-center gap-1 lg:flex">
            {NAV_ITEMS.map((item) => {
              const active = isActive(item);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    active
                      ? "bg-brand-50 text-brand-700"
                      : "text-stone-600 hover:bg-stone-100 hover:text-stone-900"
                  }`}
                >
                  {urdu ? item.ur : item.en}
                </Link>
              );
            })}
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">
          {rightPrefix ? <div className="hidden items-center gap-3 lg:flex">{rightPrefix}</div> : null}

          {!isLoading && isLoggedIn && user ? (
            <Link
              href="/dashboard"
              className="flex max-w-[10rem] items-center gap-2 rounded-full border border-stone-200 bg-white py-1 pe-3 ps-1 text-sm font-medium text-stone-800 shadow-sm transition hover:border-brand-200 hover:shadow sm:max-w-none"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-700 text-white">
                <User className="h-4 w-4" />
              </span>
              <span className="hidden max-w-[120px] truncate sm:inline">{getDisplayName(user)}</span>
            </Link>
          ) : !isLoading ? (
            <div className="flex items-center gap-2">
              <Link
                href="/register"
                className="hidden rounded-lg px-3 py-2 text-sm font-medium text-stone-700 transition hover:bg-stone-100 sm:inline-block"
              >
                {urdu ? "رجسٹر" : "Register"}
              </Link>
              <Link
                href="/login"
                className="whitespace-nowrap rounded-lg bg-brand-800 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 sm:px-5"
              >
                {urdu ? "لاگ اِن" : "Login"}
              </Link>
            </div>
          ) : (
            <div className="h-9 w-24 animate-pulse rounded-lg bg-stone-100" aria-hidden="true" />
          )}

          <button
            type="button"
            className="shrink-0 rounded-lg border border-stone-200 p-2 text-stone-700 transition hover:bg-stone-100 lg:hidden"
            aria-expanded={menuOpen}
            aria-controls="site-nav-mobile-menu"
            aria-label={menuOpen ? (urdu ? "مینو بند کریں" : "Close menu") : urdu ? "مینو کھولیں" : "Open menu"}
            onClick={() => setMenuOpen((o) => !o)}
          >
            {menuOpen ? <X className="h-5 w-5" strokeWidth={2} /> : <Menu className="h-5 w-5" strokeWidth={2} />}
          </button>
        </div>
      </nav>

      {menuOpen ? (
        <div
          id="site-nav-mobile-menu"
          className="max-h-[min(70vh,calc(100dvh-5rem))] overflow-y-auto border-t border-stone-100 bg-white px-4 py-3 shadow-lg lg:hidden"
        >
          {rightPrefix ? (
            <div className="mb-3 flex flex-wrap items-center gap-3 border-b border-stone-100 pb-3" onClick={() => setMenuOpen(false)}>
              {rightPrefix}
            </div>
          ) : null}
          <div className="flex flex-col gap-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = isActive(item);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMenuOpen(false)}
                  className={`flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium transition-colors ${
                    active ? "bg-brand-50 text-brand-700" : "text-stone-700 hover:bg-stone-50"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  {urdu ? item.ur : item.en}
                </Link>
              );
            })}
            {!isLoggedIn && !isLoading ? (
              <Link
                href="/register"
                className="mt-1 flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-medium text-stone-700 hover:bg-stone-50"
              >
                <User className="h-4 w-4 shrink-0" />
                {urdu ? "رجسٹر" : "Register"}
              </Link>
            ) : null}
          </div>
        </div>
      ) : null}
    </header>
  );
}
