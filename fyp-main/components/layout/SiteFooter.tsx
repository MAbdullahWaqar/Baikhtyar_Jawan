"use client";

import Link from "next/link";
import { Mail, MapPin } from "lucide-react";
import { useLanguage } from "@/hooks/useLanguage";
import Wordmark from "@/components/brand/Wordmark";
import { BRAND } from "@/lib/brand";
import { CONTACT, FOOTER_LINKS } from "@/components/layout/navigation";

const heading = "text-[11px] font-bold uppercase tracking-[0.2em] text-brand-300";

export function SiteFooter() {
  const { t, pick } = useLanguage();
  return (
    <footer className="bg-gradient-to-b from-[#f6f1e8] to-spark-400 px-2 pt-16 sm:px-4">
      <div className="ink-grid relative overflow-hidden rounded-t-[2.5rem] px-5 pb-6 pt-16 text-[#f6f1e8] sm:px-10">
        <p className="display text-center text-5xl sm:text-7xl lg:text-8xl">
          {t("Always", "ہمیشہ", "Hamesha")} <span className="serif text-spark-400">{t("learning,", "سیکھتے رہیں،", "seekhte rahein,")}</span>
          <br />
          {t("your", "اپنے", "apne")} <span className="serif text-spark-400">{t("way.", "انداز میں۔", "andaaz mein.")}</span>
        </p>

        <div className="mt-14 grid gap-10 text-center md:grid-cols-3">
          <div>
            <h4 className={heading}>{t("Quick Links", "فوری لنکس", "Fori Links")}</h4>
            <ul className="mt-4 space-y-2 text-sm font-bold uppercase">
              {FOOTER_LINKS.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="transition-colors hover:text-spark-400">{pick(l.label)}</Link>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col items-center justify-center">
            <Wordmark tone="light" size={56} />
            <p className="mt-4 max-w-xs text-sm text-brand-200">{t("Built for employability, inclusion, and youth empowerment.", "روزگار، شمولیت اور نوجوانوں کو بااختیار بنانے کے لیے بنایا گیا۔", "Rozgar, shamooliyat aur naujawanon ko ba-ikhtiyar banane ke liye banaya gaya.")}</p>
          </div>
          <div>
            <h4 className={heading}>{t("Contact Us", "رابطہ کریں", "Rabta Karein")}</h4>
            <ul className="mt-4 space-y-3 text-sm">
              <li className="flex items-center justify-center gap-2.5">
                <Mail className="h-4 w-4 text-spark-400" />
                <a href={`mailto:${CONTACT.email}`} className="hover:text-spark-400">{CONTACT.email}</a>
              </li>
              <li className="flex items-center justify-center gap-2.5">
                <MapPin className="h-4 w-4 text-spark-400" />
                {pick(CONTACT.address)}
              </li>
            </ul>
          </div>
        </div>

        <p className="mt-12 border-t border-white/10 pt-5 text-center text-xs text-brand-300">
          © {new Date().getFullYear()} {BRAND.name}. {t("All rights reserved.", "جملہ حقوق محفوظ ہیں۔", "Tamam huqooq mehfooz hain.")}
        </p>
      </div>
    </footer>
  );
}
