import type {
  Digest,
  Job,
  LinksResponse,
  NoteResponse,
  RelatedResponse,
  SearchResponse,
  Stats,
  TagCount,
  TimelineMonth,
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
    let message = `${response.status} ${response.statusText}`;
    try {
      const data = (await response.json()) as { error?: string };
      if (data?.error) message = data.error;
    } catch {
      // keep the status line
    }
    const failure = new Error(message) as Error & { status?: number };
    failure.status = response.status;
    throw failure;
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
  links: (path: string) =>
    getJson<LinksResponse>(`/api/links?path=${encodeURIComponent(path)}`),
  tags: () => getJson<{ items: TagCount[] }>("/api/tags"),
  timeline: (tag?: string) =>
    getJson<{ months: TimelineMonth[] }>(
      tag ? `/api/timeline?tag=${encodeURIComponent(tag)}` : "/api/timeline",
    ),
  setTags: (path: string, tags: string[]) =>
    postJson<{ path: string }>("/api/notes/tags", { path, tags }),
  saveNote: (path: string, content: string, expectedSha: string) =>
    postJson<NoteResponse>("/api/notes", {
      path,
      content,
      expected_sha: expectedSha,
    }),
  deleteNote: (path: string) =>
    postJson<{ trashed: string }>("/api/notes/delete", { path }),
  renameNote: (from: string, to: string) =>
    postJson<{ path: string }>("/api/notes/rename", { from, to }),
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
