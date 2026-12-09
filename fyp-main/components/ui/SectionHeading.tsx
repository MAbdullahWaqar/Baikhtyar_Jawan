import type { ReactNode } from "react";

type Props = {
  top: ReactNode;
  accent?: ReactNode;
  tone?: "light" | "dark";
  align?: "start" | "center";
  className?: string;
};

/** Oversized two-line heading: bold sans line plus an elegant serif accent. */
export default function SectionHeading({ top, accent, tone = "light", align = "start", className = "" }: Props) {
  const accentColour = tone === "dark" ? "text-spark-400" : "text-spark-600";
  return (
    <h2 className={`text-4xl sm:text-6xl lg:text-7xl ${align === "center" ? "text-center" : ""} ${className}`}>
      <span className="display block">{top}</span>
      {accent ? <span className={`serif block leading-[0.95] ${accentColour}`}>{accent}</span> : null}
    </h2>
  );
}
