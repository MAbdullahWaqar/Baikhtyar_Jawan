import type { ReactNode } from "react";

/** Dark, oversized opening for signed-in pages. */
export default function PageBanner({ top, accent, note }: { top: ReactNode; accent?: ReactNode; note?: ReactNode }) {
  return (
    <div className="ink-grid relative overflow-hidden rounded-3xl px-6 py-9 text-[#f6f1e8] sm:px-10 sm:py-11">
      <h1 className="rise-in text-4xl sm:text-6xl">
        <span className="display block">{top}</span>
        {accent ? <span className="serif block break-words leading-none text-spark-400">{accent}</span> : null}
      </h1>
      {note ? <p className="rise-in rise-in-1 mt-4 max-w-lg text-sm text-brand-200 sm:text-base">{note}</p> : null}
    </div>
  );
}
