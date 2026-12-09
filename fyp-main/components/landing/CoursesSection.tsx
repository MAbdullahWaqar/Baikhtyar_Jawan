"use client";

import Link from "next/link";
import { useLanguage } from "@/hooks/useLanguage";
import Reveal from "@/components/motion/Reveal";
import SectionHeading from "@/components/ui/SectionHeading";
import { courses } from "@/components/landing/content";

export default function CoursesSection() {
  const { pick, urdu } = useLanguage();
  const [first, ...rest] = pick(courses.heading).split(" ");
  return (
    <section id="explore-courses" className="mx-auto max-w-7xl scroll-mt-24 px-5 py-16 sm:px-10">
      <Reveal>
        <SectionHeading top={urdu ? pick(courses.heading) : first} accent={urdu ? undefined : rest.join(" ")} />
      </Reveal>
      <div className="mt-12 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3">
        {courses.items.map((course, i) => (
          <Reveal key={course.href} delay={i * 90}>
            <Link href={course.href} className="group notch block h-full overflow-hidden rounded-xl border-2 border-brand-900 bg-white transition-colors duration-300 hover:bg-spark-400">
              <div className="relative h-[320px] overflow-hidden">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={course.image} alt={course.name} className="h-full w-full object-cover grayscale transition duration-700 group-hover:scale-110 group-hover:grayscale-0" />
              </div>
              <div className="p-6">
                <h3 className="display text-3xl">{course.name}</h3>
                <p className="mt-2 text-xs font-extrabold uppercase tracking-[0.14em] text-spark-600 group-hover:text-brand-900">{pick(course.duration)}</p>
                <p className="mt-3 text-sm leading-relaxed text-brand-600 group-hover:text-brand-900">{pick(course.body)}</p>
              </div>
            </Link>
          </Reveal>
        ))}
      </div>
    </section>
  );
}
