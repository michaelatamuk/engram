import type {
  Digest,
  Job,
  NoteResponse,
  RelatedResponse,
  SearchResponse,
  Stats,
} from "./types";

async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
    signal,
  });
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
  search: (query: string, signal?: AbortSignal) =>
    getJson<SearchResponse>(
      `/api/search?q=${encodeURIComponent(query)}`,
      signal,
    ),
  note: (path: string) =>
    getJson<NoteResponse>(`/api/note?path=${encodeURIComponent(path)}`),
  digest: () => getJson<Digest>("/api/digest"),
  related: (path: string) =>
    getJson<RelatedResponse>(`/api/related?path=${encodeURIComponent(path)}`),
  reindex: () => postJson<Job>("/api/jobs/reindex", {}),
  job: (id: string) => getJson<Job>(`/api/jobs/${id}`),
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
};
