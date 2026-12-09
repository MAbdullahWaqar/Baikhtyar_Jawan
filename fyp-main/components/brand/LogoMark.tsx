import { BRAND } from "@/lib/brand";

/**
 * AutoMaahir mark: a bold "A" on a graphite tile whose crossbar is a copper pulse line,
 * the signal an auto-electrician reads on a meter. Flat and two-tone so it stays sharp at any size.
 */
export default function LogoMark({ size = 36, className = "" }: { size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" className={className} role="img" aria-label={BRAND.name}>
      <rect x="1" y="1" width="46" height="46" rx="12" fill="#25211c" stroke="#f6f1e8" strokeOpacity="0.22" strokeWidth="1.5" />
      <path d="M12.5 37 24 11l11.5 26" fill="none" stroke="#f6f1e8" strokeWidth="4.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M17.2 30.5h4.1l1.9-4.8 2.6 8.6 1.9-3.8h3.1" fill="none" stroke="#ff8a4c" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
