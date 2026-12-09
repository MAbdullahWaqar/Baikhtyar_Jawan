import { BookOpen, Calendar, HelpCircle, Wrench, type LucideIcon } from "lucide-react";
import type { LessonLanguage, SkillLevel, StudentProfile, TutorMode } from "@/components/lessons/types";

export const SKILL_LEVELS: SkillLevel[] = ["Beginner", "Intermediate", "Advanced"];

export const LANGUAGES: { id: LessonLanguage; label: string }[] = [
  { id: "roman_urdu", label: "Roman Urdu" },
  { id: "en", label: "English" },
  { id: "ur", label: "Urdu (اردو)" },
];

export const TRACKS: { value: string; label: string }[] = [
  { value: "auto", label: "All curricula (recommended)" },
  { value: "tevta_3m", label: "TEVTA 3-Month Auto Electrician" },
  { value: "tevta_6m", label: "TEVTA 6-Month Auto Electrician" },
  { value: "tevta_1yr", label: "TEVTA 1-Year Auto Electrician" },
  { value: "navttc_3m", label: "NAVTTC 3-Month Junior Technician" },
  { value: "navttc_6m", label: "NAVTTC 6-Month Hi-Tech Automotive" },
  { value: "btec_l2", label: "Pearson BTEC Level 2 (Electrical Units)" },
  { value: "btec_l3", label: "Pearson BTEC Level 3 (EFI/EMS)" },
];

export const MODES: { id: TutorMode; title: string; desc: string; Icon: LucideIcon }[] = [
  { id: "interactive_lesson", title: "Lesson", desc: "A step-by-step lesson on a topic", Icon: BookOpen },
  { id: "guided_diagnosis", title: "Fault diagnosis", desc: "Work through a fault with checks", Icon: Wrench },
  { id: "concept_explanation", title: "Explain a concept", desc: "Plain explanation with analogies", Icon: HelpCircle },
  { id: "study_plan", title: "Study roadmap", desc: "A plan in the right order", Icon: Calendar },
];

/** Modes that start from a topic; the others start from a described problem. */
export const isTopicMode = (mode: TutorMode) => mode === "interactive_lesson" || mode === "study_plan";

export const DEFAULT_PROFILE: StudentProfile = {
  skillLevel: "Beginner",
  preferredLanguage: "roman_urdu",
  courseTrack: "auto",
  weaknesses: "Multimeter settings, Voltage drop testing",
  strengths: "Basic safety, Tool identification",
};

export const DEFAULT_TOPIC = "Testing Car Battery Voltage and Alternator Charging System";
export const DEFAULT_QUERY =
  "Starter motor sirf click karta hai lekin engine crank nahi hota. Multimeter se kaise troubleshoot karein?";
