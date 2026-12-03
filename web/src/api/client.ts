import type {
  Annotation,
  Digest,
  GraphResponse,
  Health,
  Job,
  LinksResponse,
  Neighbourhood,
  NoteProperties,
  NoteResponse,
  NotesListResponse,
  PdfResponse,
  PropertyDef,
  ReadingItem,
  RelatedResponse,
  ReviewCard,
  SearchResponse,
  SettingsResponse,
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

let csrf = "";

export async function csrfToken(): Promise<string> {
  if (csrf) return csrf;
  const response = await fetch("/api/csrf", {
    headers: { Accept: "application/json" },
  });
  if (!response.ok) return "";
  const data = (await response.json()) as { token?: string };
  csrf = data.token ?? "";
  return csrf;
}

async function postForm<T>(url: string, form: FormData): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "X-CSRF-Token": await csrfToken() },
    body: form,
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return (await response.json()) as T;
}

async function postJson<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      "X-CSRF-Token": await csrfToken(),
    },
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
  graph: () => getJson<GraphResponse>("/api/graph"),
  neighbourhood: (path: string) =>
    getJson<Neighbourhood>(
      `/api/neighbourhood?path=${encodeURIComponent(path)}`,
    ),
  annotations: (path: string) =>
    getJson<{ items: Annotation[] }>(
      `/api/annotations?path=${encodeURIComponent(path)}`,
    ),
  annotate: (path: string, quote: string, comment: string) =>
    postJson<{ id: number; path: string }>("/api/annotations", {
      path,
      quote,
      comment,
    }),
  annotateWithMeta: (
    path: string,
    quote: string,
    comment: string,
    start: number | null,
    end: number | null,
    page: number | null,
    rects?: { x: number; y: number; width: number; height: number }[],
  ) =>
    postJson<{ id: number; path: string }>("/api/annotations", {
      path,
      quote,
      comment,
      start,
      end,
      page,
      rects,
    }),
  deleteAnnotation: (id: number) =>
    postJson<{ deleted: number }>("/api/annotations/delete", { id }),
  notesList: (where: string, sort: string) =>
    getJson<NotesListResponse>(
      `/api/notes/list?where=${encodeURIComponent(where)}&sort=${encodeURIComponent(sort)}`,
    ),
  schema: () => getJson<{ properties: PropertyDef[] }>("/api/schema"),
  saveSchema: (properties: PropertyDef[]) =>
    postJson<{
      properties: PropertyDef[];
      migration: {
        name: string;
        from: string;
        to: string;
        changed: number;
        failed: string[];
      }[];
    }>("/api/schema", { properties }),
  properties: (path: string) =>
    getJson<NoteProperties>(
      `/api/properties?path=${encodeURIComponent(path)}`,
    ),
  setProperty: (path: string, name: string, value: unknown) =>
    postJson<{ path: string; name: string; value: unknown }>(
      "/api/notes/property",
      { path, name, value },
    ),
  captureUrl: (url: string, tags: string[]) =>
    postJson<{ path: string; duplicate: boolean; error?: string }>(
      "/api/capture/url",
      { url, tags },
    ),
  transcribe: (blob: Blob, filename = "voice.webm") => {
    const form = new FormData();
    form.append("file", blob, filename);
    return postForm<{ text?: string; path?: string; error?: string }>(
      "/api/transcribe",
      form,
    );
  },
  saveNote: (path: string, content: string, expectedSha: string) =>
    postJson<NoteResponse>("/api/notes", {
      path,
      content,
      expected_sha: expectedSha,
    }),
  saveCapture: (content: string, tags: string[]) =>
    postJson<{ path: string; duplicate: boolean }>("/api/notes", {
      content,
      tags,
    }),
  deleteNote: (path: string) =>
    postJson<{ trashed: string }>("/api/notes/delete", { path }),
  renameNote: (from: string, to: string) =>
    postJson<{ path: string }>("/api/notes/rename", { from, to }),
  reindex: () => postJson<Job>("/api/jobs/reindex", {}),
  job: (id: string) => getJson<Job>(`/api/jobs/${id}`),
  bulk: (action: "tag" | "move" | "delete", paths: string[], value: string) =>
    postJson<{ changed: number; undo: string }>("/api/notes/bulk", {
      action,
      paths,
      value,
    }),
  undo: (token: string) =>
    postJson<{ restored: number }>("/api/notes/undo", { undo: token }),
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
  exportNote: (path: string, format: "md" | "html") =>
    getJson<{ text: string; filename: string; media: string }>(
      `/api/export/note?path=${encodeURIComponent(path)}&format=${format}`,
    ),
  exportDigest: () =>
    getJson<{ text: string; filename: string; media: string }>(
      "/api/export/digest",
    ),
  reading: () => getJson<{ items: ReadingItem[] }>("/api/reading"),
  saveReading: (url: string, author = "") =>
    postJson<{ path: string; duplicate?: boolean; error?: string }>(
      "/api/reading",
      { url, author },
    ),
  setReadingStatus: (path: string, status: string) =>
    postJson<{ path: string; value: unknown }>("/api/reading/status", {
      path,
      status,
    }),
  highlights: (q = "") =>
    getJson<{ items: Annotation[] }>(
      `/api/highlights?q=${encodeURIComponent(q)}`,
    ),
  highlightToNote: (id: number) =>
    postJson<{ path: string; duplicate: boolean }>("/api/highlights/note", {
      id,
    }),
  exportHighlight: (id: number) =>
    getJson<{ text: string; filename: string }>(
      `/api/highlights/export?id=${id}`,
    ),
  pdf: (path: string) =>
    getJson<PdfResponse>(`/api/pdf?path=${encodeURIComponent(path)}`),
  reviewsDue: (limit = 20) =>
    getJson<{ items: ReviewCard[] }>(`/api/reviews/due?limit=${limit}`),
  addReview: (annotationId: number) =>
    postJson<{ annotation_id: number; due: string }>("/api/reviews", {
      annotation_id: annotationId,
    }),
  answerReview: (id: number, result: "remembered" | "forgot" | "later") =>
    postJson<{ id: number; due: string; interval: number }>(
      "/api/reviews/answer",
      { id, result },
    ),
};
