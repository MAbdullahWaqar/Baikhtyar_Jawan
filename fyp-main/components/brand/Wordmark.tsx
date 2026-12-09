import LogoMark from "@/components/brand/LogoMark";
import { BRAND } from "@/lib/brand";

/** Logo mark followed by the one-line name: light "AUTO" and heavy "MAAHIR". */
export default function Wordmark({ tone = "dark", size = 40 }: { tone?: "dark" | "light"; size?: number }) {
  const ink = tone === "light" ? "text-[#f6f1e8]" : "text-brand-900";
  const [first, second] = BRAND.nameParts;
  return (
    <span className="flex items-center gap-2.5" dir="ltr">
      <LogoMark size={size} className="shrink-0" />
      <span className={`flex items-baseline text-lg uppercase leading-none tracking-[0.04em] sm:text-xl ${ink}`}>
        <span className="font-light">{first}</span>
        <span className="font-black">{second}</span>
      </span>
    </span>
  );
}
