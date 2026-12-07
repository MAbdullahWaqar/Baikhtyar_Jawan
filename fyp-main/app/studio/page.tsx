import { redirect } from "next/navigation";

// The tutor now lives at /tutor.
export default function StudioRedirect() {
  redirect("/tutor");
}
