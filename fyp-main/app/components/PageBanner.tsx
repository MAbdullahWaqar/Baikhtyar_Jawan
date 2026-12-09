
/** Oversized page opening shared by the signed-in pages. */
export default function PageBanner({ top, accent, note }: { top: string; accent: string; note?: string }) {
  return (
    <div className="topo relative overflow-hidden rounded-3xl bg-brand-900 px-6 py-10 text-[#f6f1e8] sm:px-10 sm:py-12">
      <h1 className="rise-in text-4xl sm:text-6xl">
        <span className="display block">{top}</span>
        <span className="serif block break-words leading-none text-spark-400">{accent}</span>
      </h1>
      {note ? <p className="rise-in rise-in-1 mt-4 max-w-lg text-sm text-brand-200 sm:text-base">{note}</p> : null}
    </div>
  );
}
