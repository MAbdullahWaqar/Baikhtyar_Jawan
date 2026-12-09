type Props<T extends string> = {
  value: T;
  options: { id: T; label: string }[];
  onChange: (value: T) => void;
  label: string;
};

/** Segmented single-choice control used for level and language. */
export default function ChoicePills<T extends string>({ value, options, onChange, label }: Props<T>) {
  return (
    <div role="radiogroup" aria-label={label} className="grid gap-1.5" style={{ gridTemplateColumns: `repeat(${options.length}, minmax(0, 1fr))` }}>
      {options.map((option) => {
        const on = option.id === value;
        return (
          <button
            key={option.id}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(option.id)}
            className={`rounded-lg border-2 px-2 py-2 text-xs font-extrabold transition ${
              on ? "border-brand-900 bg-brand-900 text-spark-400" : "border-brand-200 bg-white text-brand-600 hover:border-brand-400"
            }`}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
