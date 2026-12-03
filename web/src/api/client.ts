import type { Digest, Hit, Job, RelatedHit, Stats } from "./types";

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

export const api = {
  stats: () => getJson<Stats>("/api/stats"),
  search: (query: string) =>
    getJson<{ items: Hit[]; error?: string }>(
      `/api/search?q=${encodeURIComponent(query)}`,
    ),
  note: (path: string) =>
    getJson<{ path: string; text: string }>(
      `/api/note?path=${encodeURIComponent(path)}`,
    ),
  digest: () => getJson<Digest>("/api/digest"),
  related: (path: string) =>
    getJson<{ items: RelatedHit[] }>(
      `/api/related?path=${encodeURIComponent(path)}`,
    ),
  reindex: () => postJson<Job>("/api/jobs/reindex", {}),
  job: (id: string) => getJson<Job>(`/api/jobs/${id}`),
};
