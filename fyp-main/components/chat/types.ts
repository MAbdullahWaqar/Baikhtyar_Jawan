import type { UILanguage } from "@/lib/uiLanguage";

export type SessionRow = {
  dateKey: string;
  preview: string;
  messageCount: number;
};

export type ChatResource = { title: string; url: string; type: string };

export type ChatMsg = {
  role: string;
  content: string;
  at?: string;
  turnId?: string;
  sourceLanguage?: UILanguage;
  replyLanguage?: UILanguage;
  translationPending?: boolean;
  resources?: ChatResource[];
  contextStatus?: { memory?: string; resources?: string };
};
