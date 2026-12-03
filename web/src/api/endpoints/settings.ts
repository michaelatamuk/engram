import type { Health, SettingsResponse } from "../types";
import { getJson, postJson } from "./http";

export const settingsApi = {
  verify: (q: string, answer: string) =>
    postJson<{ unsupported: string[]; error?: string }>("/api/verify", {
      q,
      answer,
    }),
  extract: (paths: string[], columns: string[]) =>
    postJson<{
      columns: string[];
      rows: { path: string; values: Record<string, string> }[];
      error?: string;
    }>("/api/extract", { paths, columns }),
  settings: () => getJson<SettingsResponse>("/api/settings"),
  saveSettings: (values: Record<string, unknown>, surface = "web") =>
    postJson<{
      changes: Record<string, { from: unknown; to: unknown }>;
      settings: SettingsResponse["settings"];
    }>("/api/settings", { values, surface }),
  resetSetting: (key: string) =>
    postJson<{ removed: boolean }>("/api/settings/reset", { key }),
  resetAllSettings: () =>
    postJson<{ reset: boolean; backup: string | null }>(
      "/api/settings/reset-all",
      { confirm: true },
    ),
  exportSettings: () =>
    getJson<{ text: string; file: string }>("/api/settings/export"),
  importSettings: (text: string) =>
    postJson<{ changes: Record<string, unknown> }>("/api/settings/import", {
      text,
    }),
  settingsImpact: (keys: string[]) =>
    getJson<{ items: { key: string; label: string; message: string }[] }>(
      `/api/settings/impact?keys=${encodeURIComponent(keys.join(","))}`,
    ),
  testConnection: (service: "answers" | "meaning") =>
    postJson<{ ok: boolean; message: string }>("/api/settings/test", {
      service,
    }),
  health: () => getJson<Health>("/api/health"),
  usage: (days = 30) =>
    getJson<{
      items: {
        day: string;
        purpose: string;
        model: string;
        calls: number;
        prompt_tokens: number;
        completion_tokens: number;
      }[];
      totals: {
        calls: number;
        prompt_tokens: number;
        completion_tokens: number;
      };
      days: number;
    }>(`/api/usage?days=${days}`),
};
