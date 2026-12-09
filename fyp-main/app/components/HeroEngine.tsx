"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

type Part = { id: string; name: string; x: number; y: number; lx: number; ly: number; q: string };

// x/y: the point on the drawing, lx/ly: where its label sits.
const PARTS: Part[] = [
  { id: "plugs", name: "Spark plugs", x: 372, y: 140, lx: 250, ly: 62, q: "How do I inspect and test spark plugs?" },
  { id: "coil", name: "Ignition coil", x: 660, y: 96, lx: 498, ly: 40, q: "How do I test an ignition coil?" },
  { id: "switch", name: "Ignition switch", x: 862, y: 96, lx: 872, ly: 40, q: "How does the ignition system work?" },
  { id: "fuses", name: "Fuse box", x: 1040, y: 178, lx: 1078, ly: 108, q: "What does a fuse do and how do I test one?" },
  { id: "battery", name: "Battery", x: 1030, y: 320, lx: 1078, ly: 452, q: "How do I test a car battery?" },
  { id: "starter", name: "Starter motor", x: 892, y: 448, lx: 836, ly: 534, q: "The starter clicks but the engine will not crank. What should I check?" },
  { id: "alternator", name: "Alternator", x: 190, y: 215, lx: 34, ly: 108, q: "How do I check if the alternator is charging?" },
];

const CYLINDERS = [372, 468, 564, 660];

const WIRES = [
  "M990 262V232H950V448H920", // battery to starter
  "M990 262V214H1000V196", // battery to fuse box
  "M1000 160V96H884", // fuse box to ignition switch
  "M840 96H694", // switch to coil
  "M862 118V300H930V425H904", // switch to starter solenoid
  "M222 178V120H300V76H770V212H990V262", // alternator charging lead
  "M1075 262V236H1140V470H610V442", // earth to block
];
const LEADS = CYLINDERS.map((x, i) => `M${636 + i * 16} 118C${636 + i * 16} 150 ${x} 100 ${x} 134`);

/** Line art of the engine, drawn twice for a pencil effect. */
function EngineLines() {
  const teeth = Array.from({ length: 36 }, (_, i) => {
    const a = (i / 36) * Math.PI * 2;
    const p = (r: number) => `${(790 + r * Math.cos(a)).toFixed(1)} ${(392 + r * Math.sin(a)).toFixed(1)}`;
    return `M${p(72)}L${p(82)}`;
  }).join("");
  return (
    <g>
      {/* valve cover, head, block, sump */}
      <path d="M330 168q0-26 30-26h312q30 0 30 26v26H330Z" />
      <path d="M356 156h320M356 182h320" />
      <path d="M318 194h396v50H318Z" />
      <path d="M318 244h396v146l-22 24H340l-22-24Z" />
      <path d="M340 414h352l-26 52q-6 10-20 10H386q-14 0-20-10Z" />
      <path d="M372 432h288M384 450h264" />
      {/* cylinder bores */}
      {CYLINDERS.map((x) => (
        <path key={x} d={`M${x - 36} 250v104M${x + 36} 250v104M${x - 14} 194v26l-12 16h52l-12-16v-26`} />
      ))}
      {/* crankshaft line */}
      <path d="M318 392h396" />
      {/* spark plugs */}
      {CYLINDERS.map((x) => (
        <path key={x} d={`M${x - 9} 142v-8h18v8M${x - 5} 134v-12h10v12`} />
      ))}
      {/* pulleys and belt */}
      <circle cx="190" cy="215" r="58" />
      <circle cx="190" cy="215" r="40" />
      <path d="M190 175v80M150 215h80M162 187l56 56M218 187l-56 56" />
      <circle cx="190" cy="215" r="14" />
      <circle cx="258" cy="408" r="62" />
      <circle cx="258" cy="408" r="40" />
      <circle cx="258" cy="408" r="14" />
      <circle cx="138" cy="338" r="26" />
      <circle cx="138" cy="338" r="8" />
      <path d="M140 188Q108 262 114 330M122 358Q160 456 220 456M314 384Q300 300 244 196" />
      {/* alternator mount and engine front */}
      <path d="M244 196l74 20M240 244l78 30M258 346h60M300 440l40-12" />
      {/* flywheel, ring gear and starter */}
      <circle cx="790" cy="392" r="72" />
      <circle cx="790" cy="392" r="48" />
      <circle cx="790" cy="392" r="10" />
      <path d={teeth} />
      <path d="M714 360h6M714 424h8" />
      <rect x="858" y="426" width="84" height="46" rx="20" />
      <rect x="872" y="410" width="48" height="16" rx="7" />
      <path d="M858 438h-14v22h14M876 430v38M920 430v38" />
      {/* battery */}
      <rect x="962" y="268" width="140" height="112" rx="8" />
      <path d="M978 268v-10h24v10M1062 268v-10h24v10M962 292h140M982 322h24M994 310v24M1058 322h24" />
      <path d="M990 300v-0M968 380v6h128v-6" />
      {/* fuse box */}
      <rect x="968" y="144" width="108" height="52" rx="6" />
      <path d="M984 154v32h10v-32ZM1004 154v32h10v-32ZM1024 154v32h10v-32ZM1044 154v32h10v-32Z" />
      {/* coil pack and ignition switch */}
      <rect x="624" y="74" width="72" height="44" rx="6" />
      <path d="M636 74v-8h12v8M670 74v-8h12v8M636 118v-6M652 118v-6M668 118v-6M684 118v-6" />
      <circle cx="862" cy="96" r="22" />
      <path d="M862 82v28M854 96h16" />
    </g>
  );
}

/**
 * A pencil drawing of an engine and its electrical system with current running
 * through the wiring. Every labelled part opens a question in the tutor.
 */
export default function HeroEngine() {
  const router = useRouter();
  const [active, setActive] = useState<string | null>(null);

  const ask = (q: string) => router.push(`/tutor?q=${encodeURIComponent(q)}`);
  const view = "0 0 1200 570";

  return (
    <div>
      <div className="relative" dir="ltr">
        {/* pencil layer */}
        <svg viewBox={view} className="h-auto w-full" aria-hidden="true">
          <defs>
            <filter id="pencil-a" filterUnits="userSpaceOnUse" x="0" y="0" width="1200" height="570">
              <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="3" />
              <feDisplacementMap in="SourceGraphic" scale="4" />
            </filter>
            <filter id="pencil-b" filterUnits="userSpaceOnUse" x="0" y="0" width="1200" height="570">
              <feTurbulence type="fractalNoise" baseFrequency="0.02" numOctaves="2" seed="11" />
              <feDisplacementMap in="SourceGraphic" scale="7" />
            </filter>
            <pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
              <line x1="0" y1="0" x2="0" y2="9" stroke="#25211c" strokeWidth="1" opacity="0.28" />
            </pattern>
          </defs>

          <g fill="url(#hatch)">
            <path d="M330 168q0-26 30-26h312q30 0 30 26v26H330Z" />
            <path d="M340 414h352l-26 52q-6 10-20 10H386q-14 0-20-10Z" />
            <circle cx="190" cy="215" r="58" />
            <rect x="962" y="292" width="140" height="88" />
            <rect x="858" y="426" width="84" height="46" rx="20" />
            <rect x="624" y="74" width="72" height="44" rx="6" />
          </g>

          {/* construction lines */}
          <g stroke="#8a7e6c" strokeWidth="0.8" strokeDasharray="10 4 2 4" opacity="0.55">
            <path d="M60 392h900M190 130v180M258 320v178M790 292v200" />
            {CYLINDERS.map((x) => (
              <path key={x} d={`M${x} 100v300`} />
            ))}
          </g>

          <g className="sketch-draw" fill="none" stroke="#25211c" strokeLinecap="round" strokeLinejoin="round">
            <g filter="url(#pencil-a)" strokeWidth="2.2">
              <EngineLines />
              {CYLINDERS.map((x) => (
                <path key={x} d={`M${x - 32} 262h64v38h-64ZM${x - 32} 272h64M${x - 6} 300v82M${x + 6} 300v82`} />
              ))}
            </g>
            <g filter="url(#pencil-b)" strokeWidth="0.9" opacity="0.5">
              <EngineLines />
            </g>
            <g filter="url(#pencil-a)" strokeWidth="1.2" opacity="0.7">
              {[...WIRES, ...LEADS].map((d) => (
                <path key={d} d={d} />
              ))}
            </g>
          </g>

          {/* dimension marks and title block */}
          <g stroke="#6a5f50" strokeWidth="1" fill="none">
            <path d="M318 502v18M714 502v18M318 511h396M326 506l-8 5 8 5M706 506l8 5-8 5" />
          </g>
          <g fill="#6a5f50" fontSize="13" letterSpacing="2" fontFamily="var(--font-geist-mono), monospace">
            <text x="516" y="504" textAnchor="middle">4-CYLINDER BLOCK</text>
            <text x="24" y="540" fontWeight="700" fill="#25211c">FIG. 01</text>
            <text x="24" y="558">STARTING · CHARGING · IGNITION</text>
          </g>
        </svg>

        {/* current and labels */}
        <svg
          viewBox={view}
          className="absolute inset-0 h-full w-full select-none"
          role="group"
          aria-label="Engine electrical system. Choose a part to ask the tutor about it."
        >
          {/* live current along the wiring */}
          <g fill="none" strokeLinecap="round" strokeLinejoin="round" pointerEvents="none">
            {[...WIRES, ...LEADS].map((d) => (
              <path key={d} className="current-flow" d={d} stroke="#ee6a28" strokeWidth="2.2" />
            ))}
          </g>

          {PARTS.map((p) => {
            const on = active === p.id;
            const w = p.name.length * 9.6 + 26;
            const lx = Math.min(Math.max(p.lx - 13, 6), 1194 - w);
            return (
              <g
                key={p.id}
                className="cursor-pointer outline-none"
                role="button"
                tabIndex={0}
                aria-label={`Ask about the ${p.name}`}
                onClick={() => ask(p.q)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    ask(p.q);
                  }
                }}
                onPointerEnter={() => setActive(p.id)}
                onPointerLeave={() => setActive(null)}
                onFocus={() => setActive(p.id)}
                onBlur={() => setActive(null)}
              >
                <path d={`M${p.x} ${p.y}L${p.lx + 20} ${p.ly}`} stroke="#ee6a28" strokeWidth="1.4" fill="none" />
                <circle cx={p.x} cy={p.y} r="26" fill="transparent" />
                <circle className="hotspot-ring" cx={p.x} cy={p.y} r="11" fill="none" stroke="#ee6a28" strokeWidth="2.5" />
                <circle cx={p.x} cy={p.y} r={on ? 10 : 6} fill="#ff8a4c" stroke="#181512" strokeWidth="2.5" />
                <rect x={lx} y={p.ly - 17} width={w} height="33" rx="6" fill={on ? "#ee6a28" : "#f6f1e8"} stroke="#25211c" strokeWidth="1.6" />
                <text x={lx + w / 2} y={p.ly + 5} textAnchor="middle" fontSize="16" fontWeight="700" fill="#181512">
                  {p.name}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Small screens: the labels are too small to tap, so offer buttons too. */}
      <div className="mt-3 flex flex-wrap justify-center gap-2 md:hidden" dir="ltr">
        {PARTS.map((p) => (
          <button key={p.id} type="button" onClick={() => ask(p.q)} className="rounded-full border-2 border-brand-800 bg-[#f6f1e8] px-3 py-1.5 text-xs font-bold text-brand-900">
            {p.name}
          </button>
        ))}
      </div>
    </div>
  );
}
