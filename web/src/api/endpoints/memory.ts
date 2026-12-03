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
};
