import { postJson } from "./http";

export type EmailPull = {
  checked: number;
  imported: number;
  skipped: number;
  meetings: number;
  attachments: number;
};

export const emailApi = {
  pullEmail: (limit?: number) =>
    postJson<EmailPull>("/api/email/pull", { limit: limit ?? null }),
};
