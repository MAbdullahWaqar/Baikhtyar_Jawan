"use client";

import { useEffect, useRef, useState } from "react";
import LogoMark from "@/app/components/LogoMark";

/** Short branded opening, shown once per browser session. */
export default function Preloader() {
  const [show, setShow] = useState(true);

  const seen = useRef<boolean | null>(null);

  useEffect(() => {
    if (seen.current === null) {
      seen.current = false;
      try {
        seen.current = sessionStorage.getItem("teachus_intro") === "1";
        sessionStorage.setItem("teachus_intro", "1");
      } catch {}
    }
    const t = setTimeout(() => setShow(false), seen.current ? 0 : 2400);
    return () => clearTimeout(t);
  }, []);

  if (!show) return null;
  return (
    <div className="preloader fixed inset-0 z-[100] flex flex-col items-center justify-center bg-spark-400" aria-hidden="true">
      <div className="preloader-mark">
        <LogoMark size={72} />
      </div>
      <p className="mt-6 text-[11px] font-extrabold uppercase tracking-[0.35em] text-brand-900">Powering up your workshop</p>
      <div className="mt-4 h-[3px] w-52 bg-brand-900/15">
        <div className="preloader-bar h-full bg-brand-900" />
      </div>
    </div>
  );
}
