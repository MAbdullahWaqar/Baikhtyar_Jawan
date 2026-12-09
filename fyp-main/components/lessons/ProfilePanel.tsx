import { fieldControl, FieldLabel } from "@/components/forms/fields";
import ChoicePills from "@/components/ui/ChoicePills";
import { LANGUAGES, SKILL_LEVELS, TRACKS } from "@/components/lessons/constants";
import type { StudentProfile } from "@/components/lessons/types";

type Props = { profile: StudentProfile; onChange: (patch: Partial<StudentProfile>) => void };

const compact = `${fieldControl} !py-2.5 !text-sm`;

export default function ProfilePanel({ profile, onChange }: Props) {
  return (
    <section className="space-y-5 rounded-2xl border-2 border-brand-900 bg-white p-5">
      <h2 className="display text-2xl">Your learning profile</h2>

      <div>
        <FieldLabel>Your level</FieldLabel>
        <ChoicePills
          label="Your level"
          value={profile.skillLevel}
          options={SKILL_LEVELS.map((level) => ({ id: level, label: level }))}
          onChange={(skillLevel) => onChange({ skillLevel })}
        />
      </div>

      <div>
        <FieldLabel>Language of the lesson</FieldLabel>
        <ChoicePills label="Language of the lesson" value={profile.preferredLanguage} options={LANGUAGES} onChange={(preferredLanguage) => onChange({ preferredLanguage })} />
      </div>

      <div>
        <FieldLabel htmlFor="track">Curriculum</FieldLabel>
        <select id="track" value={profile.courseTrack} onChange={(e) => onChange({ courseTrack: e.target.value })} className={compact}>
          {TRACKS.map((track) => (
            <option key={track.value} value={track.value}>{track.label}</option>
          ))}
        </select>
      </div>

      <details className="group rounded-xl border-2 border-brand-100 bg-brand-50/60">
        <summary className="cursor-pointer select-none px-4 py-3 text-xs font-extrabold uppercase tracking-[0.1em] text-brand-600">
          Personalise further
        </summary>
        <div className="space-y-4 px-4 pb-4">
          <div>
            <FieldLabel htmlFor="weak">Topics you find hard</FieldLabel>
            <input id="weak" type="text" value={profile.weaknesses} onChange={(e) => onChange({ weaknesses: e.target.value })} className={compact} />
          </div>
          <div>
            <FieldLabel htmlFor="strong">Topics you are good at</FieldLabel>
            <input id="strong" type="text" value={profile.strengths} onChange={(e) => onChange({ strengths: e.target.value })} className={compact} />
          </div>
          <p className="text-xs text-brand-400">Separate topics with commas. Lessons reinforce the first list and build on the second.</p>
        </div>
      </details>
    </section>
  );
}
