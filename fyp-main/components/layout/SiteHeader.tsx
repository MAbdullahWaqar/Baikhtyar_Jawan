"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { Menu, User } from "lucide-react";
import { getDisplayName, useAuth } from "@/contexts/AuthContext";
import { useLanguage } from "@/hooks/useLanguage";
import Wordmark from "@/components/brand/Wordmark";
import { BRAND } from "@/lib/brand";
import { ButtonLink } from "@/components/ui/Button";
import LanguageSwitch from "@/components/layout/LanguageSwitch";
import NavMenu from "@/components/layout/NavMenu";
import { NAV_ITEMS, type NavItem } from "@/components/layout/navigation";

type SiteHeaderProps = {
  /** Shown before Login / profile on wide screens (e.g. the dashboard's language switch). */
  rightPrefix?: ReactNode;
};

export function SiteHeader({ rightPrefix }: SiteHeaderProps) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);
  const { user, isLoggedIn, isLoading } = useAuth();
  const { pick, t } = useLanguage();

  const isActive = (item: NavItem) => item.match.some((m) => pathname === m || pathname?.startsWith(`${m}/`));

  return (
    <>
      <header className="sticky top-0 z-50 bg-[#f6f1e8]/85 backdrop-blur-md">
        <nav className="flex items-center justify-between gap-3 px-4 py-3 sm:px-8">
          <Link href="/" aria-label={`${BRAND.name} home`} className="shrink-0">
            <Wordmark />
          </Link>

          <div className="hidden items-center gap-7 xl:flex">
            {NAV_ITEMS.map((item) => {
              const active = isActive(item);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative py-2 text-[11px] font-extrabold uppercase tracking-[0.14em] text-brand-900 after:absolute after:inset-x-0 after:bottom-0 after:h-[3px] after:origin-left after:bg-spark-500 after:transition-transform after:duration-300 hover:after:scale-x-100 ${
                    active ? "after:scale-x-100" : "after:scale-x-0"
                  }`}
                >
                  {pick(item.label)}
                </Link>
              );
            })}
          </div>

          <div className="flex shrink-0 items-center gap-2">
            {rightPrefix ? <div className="hidden items-center gap-3 lg:flex">{rightPrefix}</div> : null}
            <LanguageSwitch className="hidden lg:block" />
            {!isLoading && isLoggedIn && user ? (
              <ButtonLink href="/dashboard" className="!px-4 !py-3">
                <User className="h-4 w-4" />
                <span className="hidden max-w-[120px] truncate sm:inline">{getDisplayName(user)}</span>
              </ButtonLink>
            ) : !isLoading ? (
              <ButtonLink href="/login" className="whitespace-nowrap !px-5 !py-3">
                {t("Login", "لاگ اِن", "Login")}
              </ButtonLink>
            ) : (
              <div className="h-11 w-24 animate-pulse rounded-lg bg-brand-100" aria-hidden="true" />
            )}
            <button
              type="button"
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg border-2 border-brand-900 text-brand-900 transition hover:bg-brand-900 hover:text-spark-400"
              aria-expanded={menuOpen}
              aria-controls="site-menu"
              aria-label={t("Open menu", "مینو کھولیں", "Menu kholein")}
              onClick={() => setMenuOpen(true)}
            >
              <Menu className="h-5 w-5" strokeWidth={2.4} />
            </button>
          </div>
        </nav>
      </header>
      {menuOpen ? <NavMenu onClose={() => setMenuOpen(false)} isActive={isActive} /> : null}
    </>
  );
}
