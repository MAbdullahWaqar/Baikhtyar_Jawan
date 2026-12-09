"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { MessageCircle, Sparkles } from "lucide-react";
import { LandingNavbar } from "@/app/components/LandingNavbar";
import { SiteFooter } from "@/app/components/SiteFooter";
import StudioView from "@/app/components/StudioView";
import SparkyView from "@/app/components/SparkyView";

function TutorInner() {
  const view = useSearchParams().get("view") === "chat" ? "chat" : "learn";
  const tab = (active: boolean) =>
    `inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition ${
      active ? "bg-brand-800 text-white shadow-sm" : "text-stone-600 hover:bg-white hover:text-brand-800"
    }`;

  return (
    <div className="flex min-h-screen flex-col bg-gradient-to-b from-brand-50/60 via-[#f6f1e8] to-[#f6f1e8] text-stone-900">
      <LandingNavbar />
      <div className="mx-auto mt-6 flex w-fit items-center gap-1 rounded-full border border-stone-200 bg-stone-100/80 p-1">
        <Link href="/tutor" scroll={false} className={tab(view === "learn")}>
          <Sparkles className="h-4 w-4" />
          Lessons &amp; answers
        </Link>
        <Link href="/tutor?view=chat" scroll={false} className={tab(view === "chat")}>
          <MessageCircle className="h-4 w-4" />
          Chat with Sparky
        </Link>
      </div>
      <div className="flex-1">{view === "chat" ? <SparkyView /> : <StudioView />}</div>
      <SiteFooter />
    </div>
  );
}

export default function TutorPage() {
  return (
    <Suspense fallback={null}>
      <TutorInner />
    </Suspense>
  );
}
