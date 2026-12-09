import Link from "next/link";
import type { ButtonHTMLAttributes, ComponentProps } from "react";

export type ButtonVariant = "primary" | "dark" | "outline" | "light";

const base =
  "inline-flex items-center justify-center gap-2.5 rounded-lg px-6 py-3 text-xs font-extrabold uppercase tracking-[0.06em] transition-all duration-300 disabled:cursor-not-allowed disabled:opacity-60";

const variants: Record<ButtonVariant, string> = {
  primary: "bg-spark-400 text-brand-900 hover:-translate-y-0.5 hover:bg-spark-300",
  dark: "bg-brand-900 text-[#f6f1e8] hover:-translate-y-0.5 hover:bg-brand-700",
  outline: "border-2 border-brand-900 text-brand-900 hover:bg-brand-900 hover:text-[#f6f1e8]",
  light: "bg-[#f6f1e8] text-brand-900 hover:-translate-y-0.5 hover:bg-white",
};

export function buttonClass(variant: ButtonVariant = "primary", className = "") {
  return `group ${base} ${variants[variant]} ${className}`;
}

type Shared = { variant?: ButtonVariant };

export function Button({ variant, className = "", ...props }: Shared & ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button {...props} className={buttonClass(variant, className)} />;
}

export function ButtonLink({ variant, className = "", ...props }: Shared & ComponentProps<typeof Link>) {
  return <Link {...props} className={buttonClass(variant, className)} />;
}
