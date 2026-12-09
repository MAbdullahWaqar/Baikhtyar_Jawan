"use client";

import { useEffect, useRef, type ReactNode } from "react";

/**
 * Moves its content as the page scrolls. `x` and `y` are the pixels travelled while the
 * element crosses the screen; negative values move the other way.
 */
export default function Drift({
  children,
  x = 0,
  y = 0,
  className = "",
}: {
  children: ReactNode;
  x?: number;
  y?: number;
  className?: string;
}) {
  const outer = useRef<HTMLDivElement>(null);
  const inner = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const o = outer.current;
      const i = inner.current;
      if (!o || !i) return;
      const r = o.getBoundingClientRect();
      const progress = (window.innerHeight - r.top) / (window.innerHeight + r.height) - 0.5;
      const p = Math.max(-0.7, Math.min(0.7, progress));
      i.style.transform = `translate3d(${p * x}px, ${p * y}px, 0)`;
    };
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll);
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
      cancelAnimationFrame(frame);
    };
  }, [x, y]);
  return (
    <div ref={outer} className={className}>
      <div ref={inner} style={{ willChange: "transform" }}>
        {children}
      </div>
    </div>
  );
}
