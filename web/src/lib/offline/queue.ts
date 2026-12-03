import { signal } from "@preact/signals";

import { api } from "../../api/client";
import type { NoteResponse } from "../../api/types";
import { cacheNote, clearCachedNotes } from "./cache";
import { request } from "./storage";

export type SyncState = "synced" | "pending" | "conflict" | "failed";

export type QueueItem = {
  id: string;
  kind: "capture" | "save" | "url";
  path?: string;
  content: string;
  tags?: string[];
  sha?: string;
  hash?: string;
  createdAt: string;
  status: "pending" | "conflict" | "failed";
  error?: string;
};

export const syncStatus = signal<Record<string, SyncState>>({});
export const pendingCount = signal(0);
export const online = signal(
  typeof navigator === "undefined" ? true : navigator.onLine,
);

let memoryQueue: QueueItem[] = [];
let flushing = false;

async function allQueue(): Promise<QueueItem[]> {
  if (typeof indexedDB === "undefined") return Promise.resolve([...memoryQueue]);
  return request<QueueItem[]>("queue", "readonly", (s) => s.getAll()).then(
    (rows) => rows ?? [...memoryQueue],
  );
}

export async function queueFor(path: string): Promise<QueueItem | null> {
  const rows = await allQueue();
  return (
    rows
      .filter((item) => item.path === path)
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))[0] ?? null
  );
}

async function putQueue(item: QueueItem): Promise<void> {
  memoryQueue = [...memoryQueue.filter((row) => row.id !== item.id), item];
  await request("queue", "readwrite", (s) => s.put(item));
  await refreshStatuses();
}

export async function removeQueue(id: string): Promise<void> {
  memoryQueue = memoryQueue.filter((row) => row.id !== id);
  await request("queue", "readwrite", (s) => s.delete(id));
  await refreshStatuses();
}

export async function refreshStatuses(): Promise<void> {
  const rows = await allQueue();
  const next: Record<string, SyncState> = {};
  for (const item of rows) {
    if (!item.path) continue;
    const current = next[item.path];
    if (item.status === "conflict") next[item.path] = "conflict";
    else if (item.status === "failed" && current !== "conflict") {
      next[item.path] = "failed";
    } else if (!current) {
      next[item.path] = "pending";
    }
  }
  syncStatus.value = next;
  pendingCount.value = rows.length;
}

export function isOfflineError(cause: unknown): boolean {
  if (typeof navigator !== "undefined" && !navigator.onLine) return true;
  if (cause instanceof TypeError) return true;
  const status = (cause as { status?: number }).status;
  return status === 0;
}

async function digest(value: string): Promise<string> {
  try {
    const data = new TextEncoder().encode(value);
    const hash = await crypto.subtle.digest("SHA-256", data);
    return Array.from(new Uint8Array(hash))
      .map((byte) => byte.toString(16).padStart(2, "0"))
      .join("");
  } catch {
    let hash = 0;
    for (let index = 0; index < value.length; index += 1) {
      hash = (hash * 31 + value.charCodeAt(index)) >>> 0;
    }
    return `fallback-${hash.toString(16)}`;
  }
}

export async function enqueueCapture(
  content: string,
  tags: string[],
): Promise<QueueItem> {
  const hash = await digest(content);
  const rows = await allQueue();
  const existing = rows.find(
    (item) => item.kind === "capture" && item.hash === hash,
  );
  if (existing) return existing;

  const item: QueueItem = {
    id: `capture-${hash.slice(0, 16)}`,
    kind: "capture",
    content,
    tags,
    hash,
    createdAt: new Date().toISOString(),
    status: "pending",
  };
  await putQueue(item);
  return item;
}

export async function enqueueUrl(
  url: string,
  tags: string[],
): Promise<QueueItem> {
  const hash = await digest(url);
  const rows = await allQueue();
  const existing = rows.find(
    (item) => item.kind === "url" && item.hash === hash,
  );
  if (existing) return existing;

  const item: QueueItem = {
    id: `url-${hash.slice(0, 16)}`,
    kind: "url",
    content: url,
    tags,
    hash,
    createdAt: new Date().toISOString(),
    status: "pending",
  };
  await putQueue(item);
  return item;
}

export async function enqueueSave(
  note: NoteResponse,
  content: string,
): Promise<QueueItem> {
  const item: QueueItem = {
    id: `save-${note.path}-${Date.now()}`,
    kind: "save",
    path: note.path,
    content,
    sha: note.sha,
    createdAt: new Date().toISOString(),
    status: "pending",
  };
  await putQueue(item);
  await cacheNote({ ...note, raw: content });
  return item;
}

export async function markQueue(
  item: QueueItem,
  status: "pending" | "conflict" | "failed",
  error?: string,
): Promise<void> {
  await putQueue({ ...item, status, error });
}

export type FlushResult = {
  sent: number;
  conflicts: string[];
  failed: number;
};

export async function flushQueue(): Promise<FlushResult> {
  if (flushing) return { sent: 0, conflicts: [], failed: 0 };
  flushing = true;
  const result: FlushResult = { sent: 0, conflicts: [], failed: 0 };

  try {
    const rows = (await allQueue()).sort((a, b) =>
      a.createdAt.localeCompare(b.createdAt),
    );
    for (const item of rows) {
      if (item.status === "conflict") continue;
      try {
        if (item.kind === "capture") {
          await api.saveCapture(item.content, item.tags ?? []);
        } else if (item.kind === "url") {
          await api.captureUrl(item.content, item.tags ?? []);
        } else if (item.path) {
          await api.saveNote(item.path, item.content, item.sha ?? "");
        }
        await removeQueue(item.id);
        result.sent += 1;
      } catch (cause) {
        const status =
          (cause as { status?: number }).status === 409 ? "conflict" : "failed";
        if (status === "conflict") {
          result.conflicts.push(item.path ?? item.id);
        } else {
          result.failed += 1;
        }
        await markQueue(
          item,
          status,
          cause instanceof Error ? cause.message : String(cause),
        );
      }
    }
  } finally {
    flushing = false;
    await refreshStatuses();
  }
  return result;
}

export function queuePreview(item: QueueItem): string {
  const first = item.content.split("\n").find((line) => line.trim());
  return (first ?? item.content).slice(0, 90);
}

export async function clearAll(): Promise<void> {
  memoryQueue = [];
  await clearCachedNotes();
  await request("queue", "readwrite", (s) => s.clear());
  await refreshStatuses();
}
