import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from "react";

/** One class string for every text input, select and textarea in the app. */
export const fieldControl =
  "w-full rounded-xl border-2 border-brand-200 bg-white px-4 py-3 text-base text-brand-900 outline-none transition focus:border-brand-900 focus:ring-4 focus:ring-spark-400/25";

export function FieldLabel({ children, htmlFor }: { children: ReactNode; htmlFor?: string }) {
  return (
    <label htmlFor={htmlFor} className="mb-2 block text-xs font-extrabold uppercase tracking-[0.1em] text-brand-600">
      {children}
    </label>
  );
}

export function FieldHint({ children, id }: { children: ReactNode; id?: string }) {
  return (
    <p id={id} className="mt-1.5 text-xs text-brand-400">
      {children}
    </p>
  );
}

type TextFieldProps = InputHTMLAttributes<HTMLInputElement> & { label: ReactNode; hint?: ReactNode };

export function TextField({ label, hint, className = "", ...input }: TextFieldProps) {
  return (
    <div>
      <FieldLabel>{label}</FieldLabel>
      <input {...input} className={`${fieldControl} ${className}`} />
      {hint ? <FieldHint>{hint}</FieldHint> : null}
    </div>
  );
}

type SelectFieldProps = SelectHTMLAttributes<HTMLSelectElement> & { label: ReactNode };

export function SelectField({ label, children, ...select }: SelectFieldProps) {
  return (
    <div>
      <FieldLabel>{label}</FieldLabel>
      <select {...select} className={fieldControl}>
        {children}
      </select>
    </div>
  );
}

type Message = { type: "success" | "error"; text: string };

export function FormMessage({ message }: { message: Message | null }) {
  if (!message) return null;
  const tone = message.type === "success" ? "border-emerald-300 bg-emerald-50 text-emerald-800" : "border-red-300 bg-red-50 text-red-800";
  return (
    <div role="status" className={`rounded-xl border-2 px-4 py-3 text-sm font-medium ${tone}`}>
      {message.text}
    </div>
  );
}

type RadioChoiceProps = {
  name: string;
  label: string;
  checked: boolean;
  onChange: () => void;
};

export function RadioChoice({ name, label, checked, onChange }: RadioChoiceProps) {
  return (
    <label className="inline-flex cursor-pointer items-center gap-2 text-sm font-medium text-brand-700">
      <input type="radio" name={name} checked={checked} onChange={onChange} className="h-4 w-4 accent-[#ee6a28]" />
      {label}
    </label>
  );
}
