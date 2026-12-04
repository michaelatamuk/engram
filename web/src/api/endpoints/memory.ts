import { getJson, postJson } from "./http";

export type Entity = {
  name: string;
  kind: string;
  salience: number;
  pinned: boolean;
};

export type MemoryMention = {
  path: string;
  created: string;
  snippet: string;
};

export type MemoryRecord = {
  name: string;
  salience: number;
  pinned: boolean;
  mentions: MemoryMention[];
};

export type Fact = {
  path: string;
  key: string;
  subject: string;
  scope: string;
  created: string;
  valid_from: string;
  confirmed: string;
  confirmations: number;
  strength: number;
  stale: boolean;
  remind: string;
  expires: string;
  text: string;
};

export type MemoryItem = {
  key: string;
  text: string;
  subject: string;
  scope: string;
  remind: string;
  expires: string;
  created: string;
  confirmed: string;
};

export type DuplicatePair = {
  keep: Fact;
  drop: Fact;
  score: number;
};

export type FactRevision = {
  sha: string;
  created: string;
};

export type WhyRecord = Fact & {
  source: string;
  supersedes: string;
  revisions: FactRevision[];
  forgotten: boolean;
  reason: string;
};

export const memoryApi = {
  entities: (limit = 50) =>
    getJson<{ items: Entity[] }>(`/api/entities?limit=${limit}`),
  memory: (entity: string) =>
    getJson<MemoryRecord>(
      `/api/memory?entity=${encodeURIComponent(entity)}`,
    ),
  rebuild: () =>
    postJson<{ entities: number; mentions: number }>(
      "/api/entities/rebuild",
      {},
    ),
  remember: (
    text: string,
    key?: string,
    subject = "me",
    remind?: string,
    expires?: string,
    scope?: string,
  ) =>
    postJson<{ path: string; key: string; created: string }>(
      "/api/memory/remember",
      {
        text,
        key: key || null,
        subject,
        remind: remind?.trim() || null,
        expires: expires?.trim() || null,
        scope: scope?.trim() || null,
      },
    ),
  recall: (q = "", limit = 10, scope = "") =>
    getJson<{ items: Fact[] }>(
      `/api/memory/recall?q=${encodeURIComponent(q)}&limit=${limit}&scope=${encodeURIComponent(scope)}`,
    ),
  stale: (days = 365, limit = 50) =>
    getJson<{ items: Fact[] }>(
      `/api/memory/stale?days=${days}&limit=${limit}`,
    ),
  confirm: (key: string) =>
    postJson<Fact>("/api/memory/confirm", { key }),
  exportFacts: () =>
    getJson<{ version: number; facts: MemoryItem[] }>("/api/memory/export"),
  importFacts: (facts: MemoryItem[]) =>
    postJson<{ imported: number; failed: number; errors: unknown[] }>(
      "/api/memory/import",
      { facts },
    ),
  duplicates: (threshold = 0.8, limit = 20) =>
    getJson<{ items: DuplicatePair[] }>(
      `/api/memory/duplicates?threshold=${threshold}&limit=${limit}`,
    ),
  merge: (keep: string, drop: string) =>
    postJson<{ kept: string; dropped: string; path: string }>(
      "/api/memory/merge",
      { keep, drop },
    ),
  forget: (key: string, reason = "") =>
    postJson<{ path: string; trashed: string }>("/api/memory/forget", {
      key,
      reason,
    }),
  why: (key: string) =>
    getJson<WhyRecord>(
      `/api/memory/why?key=${encodeURIComponent(key)}`,
    ),
};
