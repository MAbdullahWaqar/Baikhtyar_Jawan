import { NextRequest, NextResponse } from "next/server";
import { readFileSync, existsSync } from "fs";
import { join } from "path";
import { COURSE3_SEMESTER1, COURSE3_SEMESTER2 } from "../toc-data";

type QAPair = { Question: string; Answer: string; Difficulty: string; KnowledgeDimension?: string };
type QASource = { url?: string; transcript?: string; qa_pairs: QAPair[] };
type QAMap = Record<string, QASource[]>;

const LEVEL_QUIZ_MIX: Record<string, Record<string, number>> = {
  easy: { Easy: 4, Intermediate: 1 },
  intermediate: { Easy: 1, Intermediate: 3, Hard: 1 },
  advanced: { Easy: 1, Intermediate: 1, Hard: 3 },
};

function normalizeTopicKey(title: string): string {
  return title
    .normalize("NFKC")
    .toLowerCase()
    .replace(/\s*\(theory\s*\+\s*practical\)\s*$/u, "")
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    // The course material and existing progress use the original misspelled content key.
    .replace(/\belectric trank lid open circuit\b/u, "electric trunk lid open circuit")
    .trim();
}

function questionsForLesson(bank: QAMap, title: string, semester: string): QAPair[] {
  const key = normalizeTopicKey(title);
  const pairs = new Map<string, QAPair[]>();
  for (const [topic, sources] of Object.entries(bank)) {
    const questions = sources.flatMap((source) => source.qa_pairs ?? []);
    if (!questions.length) continue;
    const normalized = normalizeTopicKey(topic);
    pairs.set(normalized, [...(pairs.get(normalized) ?? []), ...questions]);
  }

  if (pairs.has(key)) return pairs.get(key) ?? [];
  const toc = semester === "2" ? COURSE3_SEMESTER2 : COURSE3_SEMESTER1;
  const lessons = toc.topics.flatMap(({ subtopics }) =>
    subtopics.flatMap((lesson) => [lesson, ...(lesson.subSubtopics ?? [])]),
  );
  const matchingTitles = lessons.filter((lesson) => normalizeTopicKey(lesson.title) === key);
  if (matchingTitles.length !== 1) return [];
  return pairs.get(normalizeTopicKey(matchingTitles[0].contentKey)) ?? [];
}

function shuffle<T>(arr: T[]): T[] {
  const out = [...arr];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

function normalizedLevel(level: string): string {
  const lv = (level || "").toLowerCase();
  if (lv === "hard") return "advanced";
  return LEVEL_QUIZ_MIX[lv] ? lv : "easy";
}

export async function GET(request: NextRequest) {
  const title = request.nextUrl.searchParams.get("title");
  const level = request.nextUrl.searchParams.get("level") || "easy";
  const semester = request.nextUrl.searchParams.get("semester") || "1";

  if (!title?.trim()) {
    return NextResponse.json({ error: "Missing title parameter" }, { status: 400 });
  }
  if (semester !== "1" && semester !== "2") {
    return NextResponse.json({ error: "Invalid semester" }, { status: 400 });
  }

  const levelMix = LEVEL_QUIZ_MIX[normalizedLevel(level)];

  const folder = semester === "2" ? "Course3-2" : "Course3-1";
  const fileName = semester === "2" ? "Course3-2QAs.json" : "Course3-1QAs.json";

  try {
    const filePath = join(process.cwd(), "content3", folder, fileName);
    if (!existsSync(filePath)) {
      return NextResponse.json({ error: "Quiz data not found" }, { status: 404 });
    }

    const qaMap: QAMap = JSON.parse(readFileSync(filePath, "utf-8"));
    const allPairs = questionsForLesson(qaMap, title, semester);

    const allForTopic = request.nextUrl.searchParams.get("all") === "true";
    if (allForTopic) {
      return NextResponse.json({
        questions: allPairs.slice(0, 50).map((q) => ({ question: q.Question, answer: q.Answer, difficulty: q.Difficulty, knowledgeDimension: q.KnowledgeDimension ?? "Factual" })),
        quizQAs: allPairs.slice(0, 50).map((q) => ({ Question: q.Question, Answer: q.Answer, Difficulty: q.Difficulty, KnowledgeDimension: q.KnowledgeDimension ?? "Factual" })),
      });
    }

    const selected: QAPair[] = [];
    Object.entries(levelMix).forEach(([difficulty, count]) => {
      const bucket = shuffle(allPairs.filter((q) => q.Difficulty === difficulty));
      selected.push(...bucket.slice(0, count));
    });
    const needMore = 5 - selected.length;
    if (needMore > 0) {
      const remaining = shuffle(allPairs.filter((q) => !selected.includes(q)));
      selected.push(...remaining.slice(0, needMore));
    }
    const shuffled = shuffle(selected);

    return NextResponse.json({
      questions: shuffled.map((q) => ({
        question: q.Question,
        answer: q.Answer,
        difficulty: q.Difficulty,
        knowledgeDimension: q.KnowledgeDimension ?? "Factual",
      })),
    });
  } catch (err) {
    console.error("Quiz API error:", err);
    return NextResponse.json({ error: "Failed to load quiz" }, { status: 500 });
  }
}
