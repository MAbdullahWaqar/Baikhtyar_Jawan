"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { EngineLines, HatchedAreas, PistonLines } from "@/components/landing/EngineDrawing";
import { CYLINDERS, ENGINE_PARTS, LEADS, VIEWBOX, WIRES } from "@/components/landing/engineData";

const WIRING = [...WIRES, ...LEADS];

/** Pencil wobble filter: one amount of displacement per stroke layer. */
function PencilFilter({ id, frequency, seed, scale }: { id: string; frequency: number; seed: number; scale: number }) {
  return (
    <filter id={id} filterUnits="userSpaceOnUse" x="0" y="0" width="1200" height="570">
      <feTurbulence type="fractalNoise" baseFrequency={frequency} numOctaves="2" seed={seed} />
      <feDisplacementMap in="SourceGraphic" scale={scale} />
    </filter>
  );
}

/**
 * A pencil drawing of an engine and its electrical system, with current running
 * through the wiring. Labels light up as you point at a part.
 */
export default function HeroEngine() {
  const router = useRouter();
  const [active, setActive] = useState<string | null>(null);
  const { pick, t } = useLanguage();

  /** Opens Chat with Ustaad with this part's question already typed in. */
  const ask = (part: (typeof ENGINE_PARTS)[number]) => router.push(`/sparky?q=${encodeURIComponent(pick(part.question))}`);

  return (
    <div className="relative" dir="ltr">
      <svg viewBox={VIEWBOX} className="h-auto w-full" role="group" aria-label={t("Pencil drawing of an engine with its battery, starter, alternator and ignition wiring. Choose a part to ask Ustaad about it.", "انجن کا پنسل خاکہ، بیٹری، سٹارٹر، آلٹرنیٹر اور اگنیشن وائرنگ کے ساتھ", "Engine ka pencil khaka, battery, starter, alternator aur ignition wiring ke saath")}>
        <defs>
          <PencilFilter id="pencil-a" frequency={0.035} seed={3} scale={4} />
          <PencilFilter id="pencil-b" frequency={0.02} seed={11} scale={7} />
          <pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <line x1="0" y1="0" x2="0" y2="9" stroke="#25211c" strokeWidth="1" opacity="0.28" />
          </pattern>
        </defs>

        <HatchedAreas />

        <g stroke="#8a7e6c" strokeWidth="0.8" strokeDasharray="10 4 2 4" opacity="0.55" fill="none">
          <path d="M60 392h900M190 130v180M258 320v178M790 292v200" />
          {CYLINDERS.map((x) => (
            <path key={x} d={`M${x} 100v300`} />
          ))}
        </g>

        <g className="sketch-draw" fill="none" stroke="#25211c" strokeLinecap="round" strokeLinejoin="round">
          <g filter="url(#pencil-a)" strokeWidth="2.2">
            <EngineLines />
            <PistonLines />
          </g>
          <g filter="url(#pencil-b)" strokeWidth="0.9" opacity="0.5">
            <EngineLines />
          </g>
          <g filter="url(#pencil-a)" strokeWidth="1.2" opacity="0.7">
            {WIRING.map((d) => (
              <path key={d} d={d} />
            ))}
          </g>
        </g>

        {/* live current along the wiring */}
        <g fill="none" strokeLinecap="round" strokeLinejoin="round">
          {WIRING.map((d) => (
            <path key={d} className="current-flow" d={d} stroke="#ee6a28" strokeWidth="2.2" />
          ))}
        </g>

        {/* dimension line and title block */}
        <g stroke="#6a5f50" strokeWidth="1" fill="none">
          <path d="M318 502v18M714 502v18M318 511h396M326 506l-8 5 8 5M706 506l8 5-8 5" />
        </g>
        <g fill="#6a5f50" fontSize="13" letterSpacing="2" fontFamily="var(--font-geist-mono), monospace">
          <text x="516" y="504" textAnchor="middle">{t("4-CYLINDER BLOCK", "4 سلنڈر بلاک", "4-CYLINDER BLOCK")}</text>
          <text x="24" y="540" fontWeight="700" fill="#25211c">{t("FIG. 01", "شکل 01", "SHAKAL 01")}</text>
          <text x="24" y="558">{t("STARTING · CHARGING · IGNITION", "سٹارٹنگ · چارجنگ · اگنیشن", "STARTING · CHARGING · IGNITION")}</text>
        </g>

        {/* part labels */}
        {ENGINE_PARTS.map((p) => {
          const on = active === p.id;
          const label = pick(p.name);
          const w = label.length * 9.6 + 26;
          const lx = Math.min(Math.max(p.lx - 13, 6), 1194 - w);
          return (
            <g
              key={p.id}
              className="cursor-pointer outline-none"
              role="button"
              tabIndex={0}
              aria-label={t(`Ask Ustaad about the ${p.name.en}`, `${pick(p.name)} کے بارے میں استاد سے پوچھیں`, `${pick(p.name)} ke bare mein Ustaad se poochein`)}
              onClick={() => ask(p)}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  ask(p);
                }
              }}
              onPointerEnter={() => setActive(p.id)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(p.id)}
              onBlur={() => setActive(null)}
            >
              <path d={`M${p.x} ${p.y}L${p.lx + 20} ${p.ly}`} stroke="#ee6a28" strokeWidth="1.4" fill="none" />
              <circle cx={p.x} cy={p.y} r="22" fill="transparent" />
              <circle className="hotspot-ring" cx={p.x} cy={p.y} r="11" fill="none" stroke="#ee6a28" strokeWidth="2.5" />
              <circle cx={p.x} cy={p.y} r={on ? 10 : 6} fill="#ff8a4c" stroke="#181512" strokeWidth="2.5" />
              <rect x={lx} y={p.ly - 17} width={w} height="33" rx="6" fill={on ? "#ee6a28" : "#f6f1e8"} stroke="#25211c" strokeWidth="1.6" />
              <text x={lx + w / 2} y={p.ly + 5} textAnchor="middle" fontSize="16" fontWeight="700" fill="#181512">
                {label}
              </text>
            </g>
          );
        })}
      </svg>

      {/* Small screens: the drawing's labels are too small to tap, so the same questions are offered as buttons. */}
      <div className="mt-3 flex flex-wrap justify-center gap-2 md:hidden">
        {ENGINE_PARTS.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => ask(p)}
            className="rounded-full border-2 border-brand-800 bg-[#f6f1e8] px-3 py-1.5 text-xs font-bold text-brand-900"
          >
            {pick(p.name)}
          </button>
        ))}
      </div>
    </div>
  );
}
