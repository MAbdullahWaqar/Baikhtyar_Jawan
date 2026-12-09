export type SkillLevel = "Beginner" | "Intermediate" | "Advanced";
export type LessonLanguage = "roman_urdu" | "en" | "ur";
export type TutorMode = "interactive_lesson" | "guided_diagnosis" | "concept_explanation" | "study_plan";

export interface AgentStatus {
  status: string;
  model: string;
  ollama_online?: boolean;
  model_installed?: boolean;
  rag_document_count: number;
  rag_parent_count?: number;
  rag_collection: string;
  embed_model?: string;
  rerank_model?: string;
  purely_dynamic?: boolean;
}

export interface RetrievedSource {
  source: string;
  curriculum_body?: string;
  course_track?: string;
  topic: string;
  page?: string;
  citation?: string;
  rerank_score?: number;
  merged_from_parent?: boolean;
  snippet?: string;
}

export interface RecommendedResource {
  type: string;
  title: string;
  source: string;
  url: string;
  // Provenance and timing from the resource agent (optional for older responses).
  origin?: string;
  provider?: string;
  retrieval_ms?: number;
  verify_ms?: number;
  link_status?: string;
  score?: number;
  search_total_ms?: number;
  routing?: string;
  stage_ms?: Record<string, number>;
}

export interface FollowUpItem {
  question: string;
  answer: string;
  pending?: boolean;
}

export interface QuizItem {
  question: string;
  answer: string;
  difficulty: string;
  knowledge_dimension: string;
  topic: string;
}

export interface StudentProfile {
  skillLevel: SkillLevel;
  preferredLanguage: LessonLanguage;
  courseTrack: string;
  weaknesses: string;
  strengths: string;
}

export interface Telemetry {
  tokens_per_sec?: number;
  generated_tokens?: number;
  total_ms?: number;
  [key: string]: unknown;
}

/** Response shape shared by the lesson-plan and explain endpoints. */
export interface TutorResponse {
  intent?: string;
  evidence_sufficient?: boolean;
  max_rerank_score?: number;
  telemetry?: Telemetry;
  response?: string;
  lesson_plan?: string;
  retrieved_sources?: RetrievedSource[];
  recommended_resources?: RecommendedResource[];
  error?: string;
}
