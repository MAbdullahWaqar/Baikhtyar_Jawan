import { useId } from "react";

/** Teachus brand mark: a spark bolt inside an orbit ring on a deep green tile. */
export default function LogoMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" className={className} role="img" aria-label="Teachus">
      <defs>
        <linearGradient id={`${id}-bg`} x1="6" y1="4" x2="42" y2="44" gradientUnits="userSpaceOnUse">
          <stop stopColor="#1f6446" />
          <stop offset="1" stopColor="#0a251c" />
        </linearGradient>
        <linearGradient id={`${id}-bolt`} x1="20" y1="10" x2="30" y2="40" gradientUnits="userSpaceOnUse">
          <stop stopColor="#fde68a" />
          <stop offset="1" stopColor="#f59e0b" />
        </linearGradient>
      </defs>
      <rect width="48" height="48" rx="13" fill={`url(#${id}-bg)`} />
      <circle cx="24" cy="24" r="15.5" fill="none" stroke="#ffffff" strokeOpacity="0.22" strokeWidth="1.5" strokeDasharray="3 4" />
      <path d="M27.5 8.5 15.5 26.5h7.2L20.5 39.5l12-18.5h-7.4l2.4-12.5Z" fill={`url(#${id}-bolt)`} />
      <circle cx="38" cy="14" r="2.2" fill="#f59e0b" />
    </svg>
  );
}
