import { getJson, postJson } from "./http";

export const dailyApi = {
  templates: () => getJson<{ items: string[] }>("/api/templates"),
  template: (name = "daily") =>
    getJson<{ name: string; content: string }>(
      `/api/templates/content?name=${encodeURIComponent(name)}`,
    ),
  saveTemplate: (name: string, content: string) =>
    postJson<{ name: string; content: string }>("/api/templates", {
      name,
      content,
    }),
  daily: (date?: string, template = "daily") =>
    postJson<{ path: string; created: boolean }>("/api/daily", {
      date: date ?? null,
      template,
    }),
};
