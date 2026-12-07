import { redirect } from "next/navigation";

// Learners no longer browse or enrol in courses; guided learning is the entry point.
export default function CourseRedirect() {
  redirect("/tutor");
}
