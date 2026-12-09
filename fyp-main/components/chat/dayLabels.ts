import { DATE_LOCALE } from "@/lib/i18n/text";
import type { UILanguage } from "@/lib/uiLanguage";

/** Today's date in the same YYYY-MM-DD form the backend uses for each day's chat. */
export function localDateKey(date = new Date()): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

const asDate = (dateKey: string) => new Date(`${dateKey}T12:00:00`);

export type DayGroup = "today" | "yesterday" | "earlier";

export function dayGroup(dateKey: string, todayKey: string): DayGroup {
  if (dateKey === todayKey) return "today";
  const yesterday = asDate(todayKey);
  yesterday.setDate(yesterday.getDate() - 1);
  return dateKey === localDateKey(yesterday) ? "yesterday" : "earlier";
}

/** "9 Dec 2026" style date for the chat list and header. */
export function formatDay(dateKey: string, language: UILanguage): string {
  const date = asDate(dateKey);
  if (Number.isNaN(date.getTime())) return dateKey;
  return date.toLocaleDateString(DATE_LOCALE[language], { day: "numeric", month: "short", year: "numeric" });
}

export function formatTime(iso: string | undefined, language: UILanguage): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleTimeString(DATE_LOCALE[language], { hour: "2-digit", minute: "2-digit" });
}
