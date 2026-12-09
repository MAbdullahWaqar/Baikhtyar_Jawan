"use client";

import Link from "next/link";
import { useEffect } from "react";
import { X } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";
import LanguageSwitch from "@/components/layout/LanguageSwitch";
import { NAV_ITEMS, type NavItem } from "@/components/layout/navigation";

/** Full-screen menu with big links and photo tiles. */
export default function NavMenu({ onClose, isActive }: { onClose: () => void; isActive: (item: NavItem) => boolean }) {
  const { pick, t } = useLanguage();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = overflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [onClose]);

  const tiles = NAV_ITEMS.filter((item) => item.image);

  return (
    <div id="site-menu" className="menu-panel ink-grid fixed inset-0 z-[80] overflow-y-auto text-[#f6f1e8]" role="dialog" aria-modal="true">
      <div className="flex items-center justify-between px-4 py-3 sm:px-8">
        <LanguageSwitch tone="dark" />
        <button
          type="button"
          autoFocus
          onClick={onClose}
          className="flex h-11 w-11 items-center justify-center rounded-lg bg-spark-400 text-brand-900"
          aria-label={t("Close menu", "مینو بند کریں", "Menu band karein")}
        >
          <X className="h-5 w-5" strokeWidth={2.6} />
        </button>
      </div>
      <div className="grid items-center gap-10 px-5 pb-10 sm:px-10 lg:min-h-[calc(100vh-80px)] lg:grid-cols-2">
        <div className="hidden grid-cols-2 gap-4 lg:grid">
          {tiles.map((tile, i) => (
            <Link
              key={tile.href}
              href={tile.href}
              onClick={onClose}
              className={`menu-link group relative aspect-[4/3] overflow-hidden rounded-xl ${tiles.length % 2 === 1 && i === tiles.length - 1 ? "col-span-2" : ""}`}
              style={{ animationDelay: `${i * 70}ms` }}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={tile.image} alt="" className="h-full w-full object-cover grayscale transition duration-700 group-hover:scale-110 group-hover:grayscale-0" />
              <span className="display absolute bottom-3 start-3 text-xl text-spark-400">{pick(tile.label)}</span>
            </Link>
          ))}
        </div>
        <ul className="flex flex-col items-center gap-2 text-center">
          {NAV_ITEMS.map((item, i) => (
            <li key={item.href} className="menu-link" style={{ animationDelay: `${120 + i * 70}ms` }}>
              <Link
                href={item.href}
                onClick={onClose}
                className={`display block text-4xl transition-colors hover:text-spark-400 sm:text-6xl ${
                  isActive(item) ? "text-spark-400 line-through decoration-4" : ""
                }`}
              >
                {pick(item.label)}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
