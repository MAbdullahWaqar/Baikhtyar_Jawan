import Link from "next/link";
import LogoMark from "@/app/components/LogoMark";
import { Reveal } from "@/app/components/motion";
import { Mail, MapPin, Phone } from "lucide-react";

export function SiteFooter({ urdu = false }: { urdu?: boolean }) {
  const t = (en: string, ur: string) => (urdu ? ur : en);

  const platform = [
    { href: "/tutor", label: t("Tutor", "ٹیوٹر") },
    { href: "/tutor?view=chat", label: t("Chat with Sparky", "اسپارکی سے چیٹ") },
    { href: "/assessment", label: t("Practice", "پریکٹس") },
    { href: "/dashboard", label: t("My Dashboard", "میرا ڈیش بورڈ") },
  ];

  return (
    <footer className="bg-gradient-to-b from-[#f6f1e8] to-spark-400 px-2 pt-16 sm:px-4">
      <div className="topo relative overflow-hidden rounded-t-[2.5rem] bg-brand-900 px-5 pb-6 pt-16 text-[#f6f1e8] sm:px-10">
        <Reveal className="relative text-center">
          <p className="display text-5xl sm:text-7xl lg:text-8xl">
            {t("Always", "ہمیشہ")} <span className="serif text-spark-400">{t("learning,", "سیکھتے رہیں،")}</span>
            <br />
            {t("your", "اپنے")} <span className="serif text-spark-400">{t("way.", "انداز میں۔")}</span>
          </p>
        </Reveal>

        <div className="relative mt-14 grid gap-10 text-center md:grid-cols-3">
          <div>
            <h4 className="text-[11px] font-bold uppercase tracking-[0.2em] text-brand-300">{t("Pages", "صفحات")}</h4>
            <ul className="mt-4 space-y-2 text-sm font-bold uppercase">
              {platform.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="transition-colors hover:text-spark-400">
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          <div className="flex flex-col items-center justify-center">
            <LogoMark size={64} />
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-brand-200">
              {t(
                "A personalized, multilingual learning system for auto-electricians, built on NAVTTC and TEVTA curricula.",
                "آٹو الیکٹریشنز کے لیے ایک ذاتی نوعیت کا کثیر لسانی لرننگ سسٹم، جو NAVTTC اور TEVTA نصاب پر مبنی ہے۔"
              )}
            </p>
          </div>
          <div>
            <h4 className="text-[11px] font-bold uppercase tracking-[0.2em] text-brand-300">{t("Contact", "رابطہ")}</h4>
            <ul className="mt-4 space-y-3 text-sm">
              <li className="flex items-center justify-center gap-2.5">
                <Mail className="h-4 w-4 text-spark-400" />
                <a href="mailto:support@teachus.com" className="hover:text-spark-400">support@teachus.com</a>
              </li>
              <li className="flex items-center justify-center gap-2.5" dir="ltr">
                <Phone className="h-4 w-4 text-spark-400" />
                +92 300 1234567
              </li>
              <li className="flex items-center justify-center gap-2.5">
                <MapPin className="h-4 w-4 text-spark-400" />
                {t("Pakistan", "پاکستان")}
              </li>
            </ul>
          </div>
        </div>

        <p className="relative mt-12 border-t border-white/10 pt-5 text-center text-xs text-brand-300">
          © {new Date().getFullYear()} Teachus
        </p>
      </div>
    </footer>
  );
}
