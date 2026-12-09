import { CYLINDERS } from "@/components/landing/engineData";

/** Ring-gear tooth marks around the flywheel. */
const FLYWHEEL_TEETH = Array.from({ length: 36 }, (_, i) => {
  const a = (i / 36) * Math.PI * 2;
  const p = (r: number) => `${(790 + r * Math.cos(a)).toFixed(1)} ${(392 + r * Math.sin(a)).toFixed(1)}`;
  return `M${p(72)}L${p(82)}`;
}).join("");

/** Outline of the block, belt drive, flywheel and electrical components (stroke only). */
export function EngineLines() {
  return (
    <g>
      {/* valve cover, head, block, sump */}
      <path d="M330 168q0-26 30-26h312q30 0 30 26v26H330Z" />
      <path d="M356 156h320M356 182h320" />
      <path d="M318 194h396v50H318Z" />
      <path d="M318 244h396v146l-22 24H340l-22-24Z" />
      <path d="M340 414h352l-26 52q-6 10-20 10H386q-14 0-20-10Z" />
      <path d="M372 432h288M384 450h264" />
      {/* cylinder bores, crankshaft, spark plugs */}
      {CYLINDERS.map((x) => (
        <path key={x} d={`M${x - 36} 250v104M${x + 36} 250v104M${x - 14} 194v26l-12 16h52l-12-16v-26`} />
      ))}
      <path d="M318 392h396" />
      {CYLINDERS.map((x) => (
        <path key={`plug-${x}`} d={`M${x - 9} 142v-8h18v8M${x - 5} 134v-12h10v12`} />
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
      <path d="M244 196l74 20M240 244l78 30M258 346h60M300 440l40-12" />
      {/* flywheel, ring gear and starter */}
      <circle cx="790" cy="392" r="72" />
      <circle cx="790" cy="392" r="48" />
      <circle cx="790" cy="392" r="10" />
      <path d={FLYWHEEL_TEETH} />
      <rect x="858" y="426" width="84" height="46" rx="20" />
      <rect x="872" y="410" width="48" height="16" rx="7" />
      <path d="M858 438h-14v22h14M876 430v38M920 430v38" />
      {/* battery, fuse box, coil pack, ignition switch */}
      <rect x="962" y="268" width="140" height="112" rx="8" />
      <path d="M978 268v-10h24v10M1062 268v-10h24v10M962 292h140M982 322h24M994 310v24M1058 322h24M968 380v6h128v-6" />
      <rect x="968" y="144" width="108" height="52" rx="6" />
      <path d="M984 154v32h10v-32ZM1004 154v32h10v-32ZM1024 154v32h10v-32ZM1044 154v32h10v-32Z" />
      <rect x="624" y="74" width="72" height="44" rx="6" />
      <path d="M636 74v-8h12v8M670 74v-8h12v8M636 118v-6M652 118v-6M668 118v-6M684 118v-6" />
      <circle cx="862" cy="96" r="22" />
      <path d="M862 82v28M854 96h16" />
    </g>
  );
}

/** Pistons and connecting rods, drawn inside the bores. */
export function PistonLines() {
  return (
    <>
      {CYLINDERS.map((x) => (
        <path key={x} d={`M${x - 32} 262h64v38h-64ZM${x - 32} 272h64M${x - 6} 300v82M${x + 6} 300v82`} />
      ))}
    </>
  );
}

/** Areas that get pencil hatching for depth. */
export function HatchedAreas() {
  return (
    <g fill="url(#hatch)">
      <path d="M330 168q0-26 30-26h312q30 0 30 26v26H330Z" />
      <path d="M340 414h352l-26 52q-6 10-20 10H386q-14 0-20-10Z" />
      <circle cx="190" cy="215" r="58" />
      <rect x="962" y="292" width="140" height="88" />
      <rect x="858" y="426" width="84" height="46" rx="20" />
      <rect x="624" y="74" width="72" height="44" rx="6" />
    </g>
  );
}
