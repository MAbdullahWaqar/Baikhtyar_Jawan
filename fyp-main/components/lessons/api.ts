import { isTopicMode } from "@/components/lessons/constants";
import type {
  AgentStatus,
  QuizItem,
  StudentProfile,
  TutorMode,
  TutorResponse,
} from "@/components/lessons/types";

/** Request bodies and endpoints are unchanged; this module only owns talking to the backend. */

const jsonPost = (url: string, body: unknown) =>
  fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const splitList = (value: string) => value.split(",").map((item) => item.trim()).filter(Boolean);

export const toStudentPayload = (profile: StudentProfile) => ({
  skillLevel: profile.skillLevel,
  preferredLanguage: profile.preferredLanguage,
  courseTrack: profile.courseTrack,
  weaknesses: splitList(profile.weaknesses),
  strengths: splitList(profile.strengths),
});

export async function fetchAgentStatus(base: string): Promise<AgentStatus | null> {
  try {
    const res = await fetch(`${base}/api/pedagogical/status`);
    return res.ok ? await res.json() : null;
  } catch {
    return null;
  }
}

type LessonRequest = {
  base: string;
  mode: TutorMode;
  topic: string;
  query: string;
  profile: StudentProfile;
};

export async function requestLesson({ base, mode, topic, query, profile }: LessonRequest): Promise<TutorResponse> {
  const student = toStudentPayload(profile);
  const lessonOrPlan = isTopicMode(mode);
  const res = lessonOrPlan
    ? await jsonPost(`${base}/api/pedagogical/lesson-plan`, {
        topic, mode, course_track: profile.courseTrack, student_profile: student, include_resources: true,
      })
    : await jsonPost(`${base}/api/pedagogical/explain`, {
        query, mode, course_track: profile.courseTrack, student_profile: student, is_follow_up: false, include_resources: true,
      });
  return res.json();
}

type FollowUpRequest = LessonRequest & { question: string; priorContext: string };

export async function requestFollowUp({ base, mode, topic, query, profile, question, priorContext }: FollowUpRequest): Promise<TutorResponse> {
  const res = await jsonPost(`${base}/api/pedagogical/explain`, {
    query: question,
    topic: isTopicMode(mode) ? topic : query,
    course_track: profile.courseTrack,
    student_profile: toStudentPayload(profile),
    is_follow_up: true,
    prior_context: priorContext,
  });
  return res.json();
}

export async function requestQuickQuiz(base: string, mode: TutorMode, topic: string, query: string, profile: StudentProfile): Promise<QuizItem[]> {
  try {
    const res = await jsonPost(`${base}/api/pedagogical/quick-quiz`, {
      topic: isTopicMode(mode) ? topic : query,
      skill_level: profile.skillLevel,
    });
    const data = await res.json();
    return data.questions || [];
  } catch {
    return [];
  }
}

export const buildPriorContext = (firstTurn: string, extras: { question: string; answer: string }[]) =>
  [firstTurn, ...extras.map((item) => `Student: ${item.question}\nTutor: ${item.answer}`)].join("\n\n").slice(-3000);
