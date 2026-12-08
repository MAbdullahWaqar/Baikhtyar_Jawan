"use client";

import { ArrowLeft, ArrowRight, BookOpen, Check, Loader2 } from "lucide-react";
import type { FormEvent } from "react";
import type { UILanguage } from "@/lib/uiLanguage";
import {
  characterLimit, languageOptions, onboardingCopy, wordLimit,
  type StartingPoint, type Step, type TeachingStyle,
} from "./copy";
import { useOnboarding } from "./useOnboarding";

const control = "w-full rounded-xl border border-[#d9d6ce] bg-white px-4 py-3 text-base text-[#242c27] outline-none focus:border-[#426251] focus:ring-2 focus:ring-[#426251]/20";
const primary = "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl bg-[#2d493c] px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-[#223a2f] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#426251] disabled:opacity-60";
const steps = [1, 2, 3] as const;

function countWords(text: string): number {
  return text.trim() ? text.trim().split(/\s+/u).length : 0;
}

function TextAnswer({
  id, label, value, placeholder, hint, wordCount, onChange, rows, required = false,
}: {
  id: string;
  label: string;
  value: string;
  placeholder: string;
  hint?: string;
  wordCount: (count: number) => string;
  onChange: (value: string) => void;
  rows: number;
  required?: boolean;
}) {
  const words = countWords(value);
  const overLimit = words > wordLimit;
  return (
    <div>
      <label htmlFor={id} className="mb-2 block font-medium">{label}</label>
      {hint && <p id={`${id}-hint`} className="mb-3 text-sm text-[#5c645d]">{hint}</p>}
      <textarea
        id={id}
        dir="auto"
        className={`${control} block min-h-28 resize-y`}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        rows={rows}
        maxLength={characterLimit}
        aria-required={required}
        aria-invalid={overLimit}
        aria-describedby={hint ? `${id}-hint ${id}-count` : `${id}-count`}
      />
      <p id={`${id}-count`} className={`mt-2 text-end text-sm ${overLimit ? "font-medium text-red-700" : "text-[#5c645d]"}`}>
        {wordCount(words)}
      </p>
    </div>
  );
}

export default function OnboardingPage() {
  const { draft, phase, busy, error, setError, edit, move, finish, refresh, logout } = useOnboarding();
  const language = draft.preferredLanguage;
  const copy = onboardingCopy[language];
  const rightToLeft = language === "urdu";
  const editing = phase === "draft";

  function advance(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (draft.step === 1 && !draft.teachingStyle || draft.step === 2 && !draft.startingPoint
        || draft.step === 3 && !draft.learningDetails.trim()) {
      setError("required");
      return;
    }
    if (countWords(draft.experience) > wordLimit || countWords(draft.learningDetails) > wordLimit) {
      setError("tooLong");
      return;
    }
    if (draft.step === 3) void finish();
    else void move((draft.step + 1) as Step);
  }

  return (
    <main
      dir={rightToLeft ? "rtl" : "ltr"}
      lang={rightToLeft ? "ur" : language === "roman_urdu" ? "ur-Latn" : "en"}
      className={`min-h-screen bg-[#f7f5ee] text-[#252c26] ${rightToLeft ? "urdu-text [zoom:1]!" : ""}`}
    >
      <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-5 sm:px-8">
        <div className="flex items-center gap-2.5 font-semibold">
          <span className="grid size-9 place-items-center rounded-xl bg-[#2d493c] text-white">
            <BookOpen className="size-5" aria-hidden="true" />
          </span>
          <span dir="ltr">Teachus</span>
        </div>
        <button type="button" onClick={logout} className="rounded px-1 py-1 text-sm font-medium text-[#536656] underline-offset-4 hover:underline">
          {copy.signOut}
        </button>
      </header>

      <div className="mx-auto max-w-6xl px-5 pb-12 pt-8 sm:px-8 sm:pt-14">
        <div className="mb-8 max-w-3xl sm:mb-10">
          <h1 className="mb-3 text-3xl font-semibold tracking-tight sm:text-[2.6rem]">{copy.title}</h1>
          <p className="max-w-xl text-[#565f57]">{copy.intro}</p>
        </div>
        <div className="grid items-start gap-6 md:grid-cols-[16rem_minmax(0,1fr)] lg:gap-10">
          <nav aria-label={copy.title} className="rounded-2xl border border-[#dedbd1] bg-[#efede4] p-3">
            <ol className="grid gap-1.5">
              {steps.map((step) => (
                <li key={step} aria-current={step === draft.step ? "step" : undefined}
                    className={`flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-sm ${
                      step === draft.step ? "bg-white font-semibold text-[#254032] shadow-sm" : "text-[#535c54]"
                    }`}>
                  <span className={`grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold ${
                    step <= draft.step ? "bg-[#2d493c] text-white" : "bg-[#e0ded3]"
                  }`}>
                    {step < draft.step ? <Check className="size-4" aria-hidden="true" /> : step}
                  </span>
                  {copy.stages[step - 1]}
                </li>
              ))}
            </ol>
          </nav>

          <section className="rounded-2xl border border-[#dedbd1] bg-white p-5 shadow-sm sm:p-8">
            {editing ? (
              <form noValidate onSubmit={advance}>
                <h2 className="mb-6 text-xl font-semibold" aria-live="polite">{copy.stages[draft.step - 1]}</h2>
                <fieldset disabled={busy} className="min-w-0 space-y-5">
                  {draft.step === 1 && (
                    <>
                      <div>
                        <label htmlFor="learning-language" className="mb-2 block font-medium">{copy.language}</label>
                        <select id="learning-language" className={control} value={language} aria-required="true"
                                aria-describedby="learning-language-hint"
                                onChange={(event) => edit("preferredLanguage", event.target.value as UILanguage)}>
                          {Object.entries(languageOptions).map(([value, label]) =>
                            <option key={value} value={value}>{label}</option>,
                          )}
                        </select>
                        <p id="learning-language-hint" className="mt-2 text-sm text-[#5c645d]">{copy.languageHint}</p>
                      </div>
                      <div>
                        <label htmlFor="teaching-style" className="mb-2 block font-medium">{copy.teachingStyle}</label>
                        <select id="teaching-style" className={control} value={draft.teachingStyle} aria-required="true"
                                onChange={(event) => edit("teachingStyle", event.target.value as TeachingStyle | "")}>
                          <option value="">{copy.choose}</option>
                          {Object.entries(copy.teachingStyles).map(([value, label]) =>
                            <option key={value} value={value}>{label}</option>,
                          )}
                        </select>
                      </div>
                    </>
                  )}
                  {draft.step === 2 && (
                    <>
                      <div>
                        <label htmlFor="starting-point" className="mb-2 block font-medium">{copy.startingPoint}</label>
                        <select id="starting-point" className={control} value={draft.startingPoint}
                                aria-required="true" aria-describedby="starting-hint"
                                onChange={(event) => edit("startingPoint", event.target.value as StartingPoint | "")}>
                          <option value="">{copy.choose}</option>
                          {Object.entries(copy.startingPoints).map(([value, label]) =>
                            <option key={value} value={value}>{label}</option>,
                          )}
                        </select>
                        <p id="starting-hint" className="mt-2 text-sm text-[#5c645d]">{copy.startingHint}</p>
                      </div>
                      <TextAnswer id="experience" label={copy.experience} value={draft.experience} rows={4}
                                  placeholder={copy.experienceExample} wordCount={copy.wordCount}
                                  onChange={(value) => edit("experience", value)} />
                    </>
                  )}
                  {draft.step === 3 && (
                    <TextAnswer id="learning-details" label={copy.learningDetails} value={draft.learningDetails} rows={6}
                                hint={copy.learningHint} placeholder={copy.learningExample} wordCount={copy.wordCount}
                                onChange={(value) => edit("learningDetails", value)} required />
                  )}
                </fieldset>
                {error && <p role="alert" className="mt-5 rounded-lg bg-[#fff1ee] px-4 py-3 text-sm text-red-800">{copy[error]}</p>}
                <div className="mt-7 flex flex-wrap items-center justify-between gap-3 border-t border-[#eeece5] pt-5">
                  {draft.step > 1 ? (
                    <button type="button" disabled={busy} onClick={() => void move((draft.step - 1) as Step)}
                            className="inline-flex min-h-11 items-center gap-2 rounded-lg px-2 text-sm font-medium text-[#426251] hover:underline disabled:opacity-60">
                      <ArrowLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
                      {copy.back}
                    </button>
                  ) : <span />}
                  <button type="submit" className={primary} disabled={busy}>
                    {busy ? <Loader2 className="size-4 animate-spin" aria-hidden="true" /> : null}
                    {busy ? copy.waiting : draft.step < 3 ? copy.next : copy.finish}
                    {!busy && draft.step < 3 && <ArrowRight className="size-4 rtl:rotate-180" aria-hidden="true" />}
                  </button>
                </div>
              </form>
            ) : (
              <div className="flex min-h-48 flex-col justify-center gap-4" aria-live="polite">
                {phase === "failed" || phase === "load_failed" ? (
                  <>
                    <h2 className="text-xl font-semibold">{phase === "failed" ? copy.failedTitle : copy.unavailable}</h2>
                    {phase === "failed" && <p className="text-[#565f57]">{copy.failedHint}</p>}
                    <button type="button" className={`${primary} self-start`} disabled={busy}
                            onClick={() => phase === "failed" ? void finish(true) : void refresh()}>
                      {busy ? copy.waiting : copy.retry}
                    </button>
                  </>
                ) : (
                  <>
                    <Loader2 className="size-6 animate-spin text-[#426251]" aria-hidden="true" />
                    <h2 className="text-xl font-semibold">{phase === "processing" ? copy.processingTitle : copy.loading}</h2>
                    {phase === "processing" && <p className="text-[#565f57]">{copy.processingHint}</p>}
                  </>
                )}
                {error && phase !== "load_failed" && <p role="alert" className="text-sm text-red-800">{copy[error]}</p>}
              </div>
            )}
          </section>
        </div>
      </div>
    </main>
  );
}
