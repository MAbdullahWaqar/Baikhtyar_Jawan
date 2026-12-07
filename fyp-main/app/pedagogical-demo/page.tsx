import { redirect } from "next/navigation";

// The tutor experience now lives at /studio. This keeps old links and bookmarks working.
export default function PedagogicalDemoRedirect() {
  redirect("/tutor");
}
