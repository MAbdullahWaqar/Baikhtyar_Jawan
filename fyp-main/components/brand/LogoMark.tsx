import { BRAND } from "@/lib/brand";
import { LOGO_COLORS } from "@/components/brand/colors";

const { tile, cream, orange } = LOGO_COLORS;

/**
 * AutoUstaad mark: a car wearing a graduation cap on a graphite tile, with a copper
 * pulse line across the body, the signal an auto-electrician reads on a meter.
 */
export default function LogoMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="84 84 392 392" className={className} role="img" aria-label={BRAND.name}>
      <rect x="88" y="88" width="384" height="384" rx="78" fill={tile} stroke={cream} strokeOpacity="0.22" strokeWidth="8" />
      {/* Graduation cap and tassel */}
      <path d="M189 170 280 131l92 39-92 38z" fill={orange} />
      <path d="M353.5 176v50" stroke={orange} strokeWidth="9" />
      <circle cx="353.5" cy="227" r="10" fill={orange} />
      {/* Car body, windscreen and wheels */}
      <rect x="184" y="370" width="44" height="50" rx="11" fill={cream} />
      <rect x="332" y="370" width="45" height="50" rx="11" fill={cream} />
      <path
        d="M199 291 221 242q7-17 27-17h64q20 0 27 17l22 49q37 9 37 40v47q0 10-10 10H173q-9 0-9-10v-47q0-31 35-40z"
        fill={cream}
      />
      <path d="m228 285 16-35q2-4 8-4h56q6 0 8 4l16 35z" fill={tile} />
      {/* Pulse line */}
      <path
        d="M181 339h50l17-25 25 52 24-44 16 17h67"
        fill="none"
        stroke={orange}
        strokeWidth="17"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
