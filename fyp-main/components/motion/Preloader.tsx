"use client";

import { useEffect, useRef, useState } from "react";
import LogoMark from "@/components/brand/LogoMark";
import { useLanguage } from "@/hooks/useLanguage";

const SEEN_KEY = "teachus_intro";

/** Short branded opening, shown once per browser session. */
export default function Preloader() {
  const { t } = useLanguage();
  const [show, setShow] = useState(true);
  const seen = useRef<boolean | null>(null);

  useEffect(() => {
    if (seen.current === null) {
      seen.current = false;
      try {
        seen.current = sessionStorage.getItem(SEEN_KEY) === "1";
        sessionStorage.setItem(SEEN_KEY, "1");
      } catch {
        /* storage unavailable: just play the intro */
      }
    }
    const timer = setTimeout(() => setShow(false), seen.current ? 0 : 2400);
    return () => clearTimeout(timer);
  }, []);

  if (!show) return null;
  return (
    <div className="preloader fixed inset-0 z-[100] flex flex-col items-center justify-center bg-brand-900" aria-hidden="true">
      <div className="preloader-mark">
        <LogoMark size={72} />
      </div>
      <p className="mt-6 text-[11px] font-extrabold uppercase tracking-[0.35em] text-spark-400">{t("Powering up your workshop", "آپ کی ورکشاپ تیار ہو رہی ہے", "Aap ki workshop tayyar ho rahi hai")}</p>
      <div className="mt-4 h-[3px] w-52 bg-white/15">
        <div className="preloader-bar h-full bg-spark-400" />
      </div>
    </div>
  );
}
