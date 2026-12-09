"use client";

import PageShell from "@/components/layout/PageShell";
import PageBanner from "@/components/ui/PageBanner";
import AnswerCard from "@/components/lessons/AnswerCard";
import FollowUpChat from "@/components/lessons/FollowUpChat";
import LessonSetup from "@/components/lessons/LessonSetup";
import { EmptyCard, LoadingCard } from "@/components/lessons/LessonStates";
import ProfilePanel from "@/components/lessons/ProfilePanel";
import QuizPanel from "@/components/lessons/QuizPanel";
import ResourceList from "@/components/lessons/ResourceList";
import SourceList from "@/components/lessons/SourceList";
import TechnicalDetails from "@/components/lessons/TechnicalDetails";
import { LANGUAGES } from "@/components/lessons/constants";
import { useGuidedLesson } from "@/components/lessons/useGuidedLesson";

/** Guided Lessons: setup on the left, the lesson and everything that follows it on the right. */
export default function GuidedLessonsPage() {
  const lesson = useGuidedLesson();
  const languageLabel = LANGUAGES.find((l) => l.id === lesson.profile.preferredLanguage)?.label ?? "";

  return (
    <PageShell>
      <main className="mx-auto w-full max-w-7xl space-y-6 px-4 py-6 sm:px-8">
        <PageBanner
          top="Guided"
          accent="lessons"
          note="Pick a topic or describe a fault. You get a lesson matched to your level and language, with videos, articles and PDFs right under it."
        />

        <div className="grid items-start gap-6 lg:grid-cols-12">
          <div className="space-y-5 lg:sticky lg:top-24 lg:col-span-4">
            <ProfilePanel profile={lesson.profile} onChange={lesson.updateProfile} />
            <LessonSetup
              mode={lesson.mode}
              onModeChange={lesson.setMode}
              topic={lesson.topic}
              onTopicChange={lesson.setTopic}
              query={lesson.query}
              onQueryChange={lesson.setQuery}
              isLoading={lesson.isLoading}
              onGenerate={lesson.generate}
            />
          </div>

          <div className="min-w-0 space-y-6 lg:col-span-8">
            {lesson.isLoading ? (
              <LoadingCard level={lesson.profile.skillLevel} language={languageLabel} />
            ) : lesson.resultText ? (
              <>
                <AnswerCard
                  text={lesson.resultText}
                  intent={lesson.intent}
                  evidenceSufficient={lesson.evidenceSufficient}
                  onExport={lesson.exportPocketCard}
                  onQuiz={lesson.openQuiz}
                />
                <ResourceList resources={lesson.resources} />
                {lesson.quizOpen && <QuizPanel items={lesson.quizItems} loading={lesson.loadingQuiz} level={lesson.profile.skillLevel} />}
                <FollowUpChat
                  items={lesson.followUps}
                  loading={lesson.isFollowUpLoading}
                  query={lesson.followUpQuery}
                  onQueryChange={lesson.setFollowUpQuery}
                  onSend={lesson.sendFollowUp}
                />
                <SourceList sources={lesson.sources} />
              </>
            ) : (
              <EmptyCard />
            )}

            <TechnicalDetails
              status={lesson.status}
              loadingStatus={lesson.loadingStatus}
              onRefresh={lesson.checkStatus}
              telemetry={lesson.telemetry}
              maxRerankScore={lesson.maxRerankScore}
              resources={lesson.resources}
            />
            <p className="text-center text-xs text-brand-400">
              Lessons are written by AI from curriculum material and can contain mistakes. Always follow workshop safety rules.
            </p>
          </div>
        </div>
      </main>
    </PageShell>
  );
}
