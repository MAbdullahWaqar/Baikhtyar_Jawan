import { redirect } from "next/navigation";

// Sparky chat is now a view of the tutor page.
export default function SparkyRedirect() {
  redirect("/tutor?view=chat");
}
