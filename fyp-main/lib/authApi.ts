import { backendUrl } from "@/lib/backendUrl";
import { SERVER_ERRORS, tooManyAttempts, type ServerErrorInfo } from "@/lib/validation/serverErrors";
import type { Text3 } from "@/lib/i18n/text";

/** A failure answered by the backend, already matched to text in all three languages when known. */
export class ApiError extends Error {
  code: string;
  info: ServerErrorInfo | null;
  retryAfter?: number;

  constructor(data: { error?: string; code?: string; retryAfter?: number }) {
    super(data.error || "Request failed.");
    this.code = data.code || "unknown";
    this.retryAfter = data.retryAfter;
    this.info =
      this.code === "too_many_attempts"
        ? { text: tooManyAttempts(this.retryAfter) }
        : (SERVER_ERRORS[this.code] ?? null);
  }

  /** Text for the current language, falling back to the backend's English message. */
  text(pick: (text: Text3) => string): string {
    return this.info ? pick(this.info.text) : this.message;
  }
}

async function postJson(path: string, body: unknown): Promise<{ ok: boolean; data: Record<string, unknown> }> {
  const response = await fetch(backendUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = (await response.json().catch(() => ({}))) as Record<string, unknown>;
  return { ok: response.ok, data };
}

export async function verifyEmail(token: string): Promise<void> {
  const { ok, data } = await postJson("/api/verify-email", { token });
  if (!ok) throw new ApiError(data as { error?: string; code?: string });
}

export async function resendVerification(email: string): Promise<void> {
  const { ok, data } = await postJson("/api/resend-verification", { email });
  if (!ok) throw new ApiError(data as { error?: string; code?: string; retryAfter?: number });
}
