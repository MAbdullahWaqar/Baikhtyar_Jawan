import Link from "next/link";
import LogoMark from "@/app/components/LogoMark";
import { Mail, MapPin, Phone } from "lucide-react";

export function SiteFooter({ urdu = false }: { urdu?: boolean }) {
  const t = (en: string, ur: string) => (urdu ? ur : en);

  const platform = [
    { href: "/#how-it-works", label: t("How it works", "یہ کیسے کام کرتا ہے") },
    { href: "/tutor", label: t("Tutor", "ٹیوٹر") },
    { href: "/tutor?view=chat", label: t("Chat with Sparky", "اسپارکی سے چیٹ") },
    { href: "/assessment", label: t("Practice", "پریکٹس") },
    { href: "/dashboard", label: t("My Dashboard", "میرا ڈیش بورڈ") },
  ];

  return (
    <footer className="bg-brand-900 text-stone-300">
      <div className="mx-auto max-w-7xl px-5 py-14 sm:px-8">
        <div className="grid grid-cols-1 gap-10 md:grid-cols-12">
          <div className="md:col-span-5">
            <div className="flex items-center gap-2.5">
              <LogoMark size={38} className="shrink-0" />
              <span className="text-xl font-bold tracking-tight text-white">Teachus</span>
            </div>
            <p className="mt-4 max-w-sm text-sm leading-relaxed text-stone-400">
              {t(
                "A personalized, multilingual learning system for auto-electricians, built on NAVTTC and TEVTA curricula.",
                "آٹو الیکٹریشنز کے لیے ایک ذاتی نوعیت کا کثیر لسانی لرننگ سسٹم، جو NAVTTC اور TEVTA نصاب پر مبنی ہے۔"
              )}
            </p>
          </div>

          <div className="md:col-span-2">
            <h4 className="text-xs font-semibold uppercase tracking-[0.12em] text-white">{t("Platform", "پلیٹ فارم")}</h4>
            <ul className="mt-4 space-y-2.5 text-sm">
              {platform.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="transition-colors hover:text-spark-400">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>


          <div className="md:col-span-3">
            <h4 className="text-xs font-semibold uppercase tracking-[0.12em] text-white">{t("Contact", "رابطہ")}</h4>
            <ul className="mt-4 space-y-3 text-sm">
              <li className="flex items-center gap-2.5">
                <Mail className="h-4 w-4 shrink-0 text-spark-400" />
                <a href="mailto:support@teachus.com" className="transition-colors hover:text-spark-400">
                  support@teachus.com
                </a>
              </li>
              <li className="flex items-center gap-2.5">
                <Phone className="h-4 w-4 shrink-0 text-spark-400" />
                <a href="tel:+923001234567" className="transition-colors hover:text-spark-400" dir="ltr">
                  +92 300 1234567
                </a>
              </li>
              <li className="flex items-center gap-2.5">
                <MapPin className="h-4 w-4 shrink-0 text-spark-400" />
                {t("Islamabad, Pakistan", "اسلام آباد، پاکستان")}
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-12 flex flex-col items-center justify-between gap-3 border-t border-white/10 pt-6 text-xs text-stone-500 sm:flex-row">
          <p>© {new Date().getFullYear()} Teachus. {t("All rights reserved.", "جملہ حقوق محفوظ ہیں۔")}</p>
          <p>{t("Built for employability, inclusion, and youth empowerment.", "روزگار، شمولیت اور نوجوانوں کے بااختیار ہونے کے لیے۔")}</p>
        </div>
      </div>
    </footer>
  );
}
