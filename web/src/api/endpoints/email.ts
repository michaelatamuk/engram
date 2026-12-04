import { getJson, postJson } from "./http";

export type EmailPull = {
  checked: number;
  imported: number;
  skipped: number;
  meetings: number;
  attachments: number;
};

export type EmailStatus = {
  auto_minutes: number;
  last_pull: string;
  last_error: string;
};

export const emailApi = {
  pullEmail: (limit?: number) =>
    postJson<EmailPull>("/api/email/pull", { limit: limit ?? null }),
  emailStatus: () => getJson<EmailStatus>("/api/email/status"),
};
