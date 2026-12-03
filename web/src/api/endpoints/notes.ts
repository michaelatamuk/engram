import type {
  NoteProperties,
  NoteResponse,
  NotesListResponse,
  PropertyDef,
} from "../types";
import { getJson, postForm, postJson } from "./http";

export const notesApi = {
  note: (path: string) =>
    getJson<NoteResponse>(`/api/note?path=${encodeURIComponent(path)}`),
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
  setTags: (path: string, tags: string[]) =>
    postJson<{ path: string }>("/api/notes/tags", { path, tags }),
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
  history: (path: string) =>
    getJson<{ items: { sha: string; created: string }[] }>(
      `/api/notes/history?path=${encodeURIComponent(path)}`,
    ),
  restoreRevision: (path: string, sha: string) =>
    postJson<{ path: string; sha?: string | null }>("/api/notes/restore", {
      path,
      sha,
    }),
  trash: () =>
    getJson<{
      items: { name: string; path: string; deleted: string }[];
    }>("/api/trash"),
  restoreTrash: (name: string) =>
    postJson<{ path: string }>("/api/trash/restore", { name }),
  renameNote: (from: string, to: string) =>
    postJson<{ path: string }>("/api/notes/rename", { from, to }),
  bulk: (action: "tag" | "move" | "delete", paths: string[], value: string) =>
    postJson<{ changed: number; undo: string }>("/api/notes/bulk", {
      action,
      paths,
      value,
    }),
  undo: (token: string) =>
    postJson<{ restored: number }>("/api/notes/undo", { undo: token }),
  exportNote: (path: string, format: "md" | "html") =>
    getJson<{ text: string; filename: string; media: string }>(
      `/api/export/note?path=${encodeURIComponent(path)}&format=${format}`,
    ),
  exportDigest: () =>
    getJson<{ text: string; filename: string; media: string }>(
      "/api/export/digest",
    ),
};
