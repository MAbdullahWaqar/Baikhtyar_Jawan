"use client";

import type { ReactNode } from "react";
import { useLanguage } from "@/hooks/useLanguage";
import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";

type Props = {
  children: ReactNode;
  /** Passed to the header (e.g. the dashboard's language switch). */
  headerExtra?: ReactNode;
  footer?: boolean;
  className?: string;
};

/** Header, themed background and optional footer shared by ordinary pages. */
export default function PageShell({ children, headerExtra, footer = true, className = "" }: Props) {
  const { urdu } = useLanguage();
  return (
    <div className={`page-bg flex min-h-screen flex-col overflow-x-clip text-brand-900 ${urdu ? "urdu-text" : ""} ${className}`}>
      <SiteHeader rightPrefix={headerExtra} />
      <div className="flex-1">{children}</div>
      {footer ? <SiteFooter /> : null}
    </div>
  );
}
