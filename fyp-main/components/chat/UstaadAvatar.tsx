import Image from "next/image";
import chatbotIcon from "@/app/images/chatbot.png";
import { useLanguage } from "@/hooks/useLanguage";
import { BRAND } from "@/lib/brand";

const SIZES = { sm: "h-9 w-9", md: "h-12 w-12", lg: "h-20 w-20" } as const;

/** Ustaad's round avatar, optionally with a green "online" dot. */
export default function UstaadAvatar({ size = "md", online = false }: { size?: keyof typeof SIZES; online?: boolean }) {
  const { pick } = useLanguage();
  return (
    <span className={`relative inline-flex shrink-0 items-center justify-center rounded-full bg-spark-400 p-1.5 ring-2 ring-brand-900/10 ${SIZES[size]}`}>
      <Image src={chatbotIcon} alt={pick(BRAND.tutorName)} className="h-full w-full object-contain" priority={size !== "sm"} />
      {online ? <span className="absolute bottom-0 end-0 h-3 w-3 rounded-full border-2 border-brand-900 bg-emerald-400" aria-hidden="true" /> : null}
    </span>
  );
}
