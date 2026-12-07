"use client";

import { useEffect, useState } from "react";
import { FileText, PlayCircle, Newspaper, TrendingUp } from "lucide-react";

const QUESTION = "Mera starter click karta hai lekin crank nahi hota. Kya masla hai?";
const ANSWER =
  "Pehle battery voltage check karein. Cranking ke waqt voltage bohat gir jaye to battery ya cable weak hai. Phir starter ki supply (terminal 30) check karein.";

const RESOURCES = [
  { icon: PlayCircle, kind: "Video", title: "Starting system: how it works" },
  { icon: Newspaper, kind: "Article", title: "Testing the starter circuit" },
  { icon: FileText, kind: "PDF", title: "Cranking voltage drop checks" },
];

/** A looping, illustrative tutor conversation shown in the landing hero. */
export default function HeroDemo() {
  const [typedQ, setTypedQ] = useState("");
  const [typedA, setTypedA] = useState("");
  const [phase, setPhase] = useState<"q" | "think" | "a" | "res" | "done">("q");

  useEffect(() => {
    const reduced = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setTypedQ(QUESTION);
      setTypedA(ANSWER);
      setPhase("done");
      return;
    }
    let cancelled = false;
    const timers: ReturnType<typeof setTimeout>[] = [];
    const wait = (ms: number) =>
      new Promise<void>((res) => {
        timers.push(setTimeout(res, ms));
      });
    const type = async (text: string, set: (s: string) => void, speed: number) => {
      for (let i = 1; i <= text.length && !cancelled; i++) {
        set(text.slice(0, i));
        await wait(speed);
      }
    };
    (async () => {
      while (!cancelled) {
        setTypedQ("");
        setTypedA("");
        setPhase("q");
        await wait(700);
        await type(QUESTION, setTypedQ, 32);
        setPhase("think");
        await wait(1100);
        setPhase("a");
        await type(ANSWER, setTypedA, 16);
        await wait(300);
        setPhase("res");
        await wait(1600);
        setPhase("done");
        await wait(4200);
      }
    })();
    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
    };
  }, []);

  const showRes = phase === "res" || phase === "done";
  const progress = phase === "done" ? 54 : 52;

  return (
    <div className="relative" dir="ltr">
      <div className="absolute -inset-6 rounded-[2rem] bg-spark-500/20 blur-3xl" aria-hidden="true" />
      <div className="relative overflow-hidden rounded-3xl border border-white/15 bg-white/[0.07] p-1.5 shadow-2xl backdrop-blur-xl">
        <div className="rounded-[1.25rem] bg-[#0d1f18]/90 p-4 sm:p-5">
          {/* window bar */}
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
              <span className="h-2.5 w-2.5 rounded-full bg-white/20" />
            </div>
            <span className="rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-100/80">
              Roman Urdu · Intermediate
            </span>
          </div>

          {/* learner */}
          <div className="flex justify-end">
            <div className="max-w-[88%] rounded-2xl rounded-br-md bg-spark-500 px-4 py-2.5 text-sm font-medium leading-relaxed text-stone-900">
              {typedQ}
              {phase === "q" && <span className="caret" />}
            </div>
          </div>

          {/* tutor */}
          <div className="mt-3 flex items-start gap-2.5">
            <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-spark-300 to-spark-600 text-[11px] font-bold text-stone-900">
              S
            </span>
            <div className="min-h-[2.5rem] max-w-[90%] rounded-2xl rounded-tl-md bg-white/10 px-4 py-2.5 text-sm leading-relaxed text-emerald-50/95">
              {phase === "q" && <span className="text-emerald-100/40">…</span>}
              {phase === "think" && (
                <span className="inline-flex items-center gap-1 py-1">
                  <i className="dot" />
                  <i className="dot [animation-delay:150ms]" />
                  <i className="dot [animation-delay:300ms]" />
                </span>
              )}
              {(phase === "a" || showRes) && (
                <>
                  {typedA}
                  {phase === "a" && <span className="caret" />}
                </>
              )}
            </div>
          </div>

          {/* recommended resources */}
          <div className="mt-4 grid gap-2 sm:grid-cols-3">
            {RESOURCES.map((r, i) => (
              <div
                key={r.kind}
                className={`rounded-xl border border-white/10 bg-white/[0.06] p-3 transition-all duration-500 ${
                  showRes ? "translate-y-0 opacity-100" : "translate-y-3 opacity-0"
                }`}
                style={{ transitionDelay: showRes ? `${i * 140}ms` : "0ms" }}
              >
                <r.icon className="h-4 w-4 text-spark-400" />
                <p className="mt-1.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-200/60">{r.kind}</p>
                <p className="mt-0.5 text-xs font-medium leading-snug text-white/90">{r.title}</p>
              </div>
            ))}
          </div>

          {/* progress */}
          <div className="mt-4 rounded-xl border border-white/10 bg-white/[0.04] px-3.5 py-3">
            <div className="flex items-center justify-between text-xs">
              <span className="inline-flex items-center gap-1.5 font-medium text-emerald-100/80">
                <TrendingUp className="h-3.5 w-3.5 text-spark-400" />
                Your learning progress
              </span>
              <span className="font-bold tabular-nums text-white">{progress}%</span>
            </div>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div
                className="h-full rounded-full bg-gradient-to-r from-emerald-400 to-spark-400 transition-all duration-1000"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
