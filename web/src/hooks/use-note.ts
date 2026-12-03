import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type {
  Annotation,
  LinksResponse,
  NoteProperties,
  NoteResponse,
  RelatedHit,
  Stats,
} from "../api/types";
import {
  cacheNote,
  cachedNote,
  enqueueSave,
  isOfflineError,
  queueFor,
  removeQueue,
  syncStatus,
  type QueueItem,
  type SyncState,
} from "../lib/offline";
import { navigate, pushToast } from "../store";

const EMPTY_LINKS: LinksResponse = { backlinks: [], outgoing: [] };

export type NoteMode = "view" | "edit" | "rename";

export type NoteController = {
  note: Signal<NoteResponse | null>;
  links: Signal<LinksResponse>;
  related: Signal<RelatedHit[]>;
  draft: Signal<string>;
  mode: Signal<NoteMode>;
  conflict: Signal<boolean>;
  error: Signal<string>;
  newName: Signal<string>;
  confirming: Signal<boolean>;
  vault: Signal<Stats | null>;
  tagInput: Signal<string>;
  annotations: Signal<Annotation[]>;
  picked: Signal<string>;
  comment: Signal<string>;
  props: Signal<NoteProperties>;
  propDrafts: Signal<Record<string, string>>;
  propChecked: Signal<Record<string, boolean>>;
  offlineCopy: Signal<boolean>;
  queued: Signal<QueueItem | null>;
  status: () => SyncState;
  save: () => Promise<void>;
  resolveQueued: (choice: "mine" | "theirs" | "both") => Promise<void>;
  remove: () => Promise<void>;
  download: (format: "md" | "html") => Promise<void>;
  rename: () => Promise<void>;
  addAnnotation: () => Promise<void>;
  dropAnnotation: (id: number) => Promise<void>;
  saveProperty: (name: string, kind: string, raw: string) => Promise<void>;
};

export function headings(text: string): string[] {
  return text
    .split("\n")
    .filter((line) => /^#{1,3}\s+/.test(line))
    .map((line) => line.replace(/^#{1,3}\s+/, "").trim());
}

export function readingMinutes(text: string): number {
  const words = text.split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 200));
}

function bodyOf(raw: string): string {
  const match = raw.match(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/);
  return match ? raw.slice(match[0].length) : raw;
}

export function useNote(path: string): NoteController {
  const note = useSignal<NoteResponse | null>(null);
  const links = useSignal<LinksResponse>(EMPTY_LINKS);
  const related = useSignal<RelatedHit[]>([]);
  const draft = useSignal("");
  const mode = useSignal<NoteMode>("view");
  const conflict = useSignal(false);
  const error = useSignal("");
  const newName = useSignal("");
  const confirming = useSignal(false);
  const vault = useSignal<Stats | null>(null);
  const tagInput = useSignal("");
  const annotations = useSignal<Annotation[]>([]);
  const picked = useSignal("");
  const comment = useSignal("");
  const props = useSignal<NoteProperties>({ schema: [], values: {} });
  const propDrafts = useSignal<Record<string, string>>({});
  const propChecked = useSignal<Record<string, boolean>>({});
  const offlineCopy = useSignal(false);
  const queued = useSignal<QueueItem | null>(null);

  function syncProperties(data: NoteProperties) {
    props.value = data;
    const drafts: Record<string, string> = {};
    const checks: Record<string, boolean> = {};
    for (const [name, value] of Object.entries(data.values)) {
      const text = Array.isArray(value) ? value.join(", ") : String(value);
      drafts[name] = text;
      checks[name] = text.toLowerCase() === "true";
    }
    propDrafts.value = drafts;
    propChecked.value = checks;
  }

  useEffect(() => {
    api
      .stats()
      .then((data) => {
        vault.value = data;
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;

    picked.value = "";
    comment.value = "";
    offlineCopy.value = false;

    api
      .note(path)
      .then((data) => {
        if (cancelled) return;
        note.value = data;
        draft.value = data.raw;
        void cacheNote(data);
      })
      .catch(async (cause: unknown) => {
        const cached = await cachedNote(path);
        if (cancelled) return;
        if (cached) {
          note.value = cached;
          draft.value = cached.raw;
          offlineCopy.value = true;
          error.value = "";
        } else {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });

    void queueFor(path).then((item) => {
      if (!cancelled) queued.value = item;
    });

    api
      .links(path)
      .then((data) => {
        if (!cancelled) links.value = data;
      })
      .catch(() => undefined);

    api
      .related(path)
      .then((data) => {
        if (!cancelled) related.value = data.items;
      })
      .catch(() => undefined);

    api
      .annotations(path)
      .then((data) => {
        if (!cancelled) annotations.value = data.items;
      })
      .catch(() => undefined);

    api
      .properties(path)
      .then((data) => {
        if (!cancelled) syncProperties(data);
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, [path]);

  const status = (): SyncState =>
    syncStatus.value[path] ?? (queued.value ? "pending" : "synced");

  const save = async () => {
    const current = note.value;
    if (!current) return;
    try {
      await api.saveNote(path, draft.value, current.sha);
      const fresh = await api.note(path);
      note.value = fresh;
      draft.value = fresh.raw;
      conflict.value = false;
      offlineCopy.value = false;
      queued.value = null;
      mode.value = "view";
      void cacheNote(fresh);
      pushToast("Saved");
    } catch (cause) {
      if (isOfflineError(cause)) {
        const item = await enqueueSave(current, draft.value);
        queued.value = item;
        const offlineNote = {
          ...current,
          raw: draft.value,
          text: bodyOf(draft.value),
        };
        note.value = offlineNote;
        void cacheNote(offlineNote);
        offlineCopy.value = true;
        mode.value = "view";
        pushToast("Saved on this device; it will sync when online");
        return;
      }
      const status = (cause as { status?: number }).status;
      conflict.value = status === 409;
      error.value = cause instanceof Error ? cause.message : String(cause);
      if (!conflict.value) pushToast(error.value);
    }
  };

  const resolveQueued = async (choice: "mine" | "theirs" | "both") => {
    const item = queued.value;
    if (!item) return;
    try {
      if (choice === "theirs") {
        await removeQueue(item.id);
        const fresh = await api.note(path);
        note.value = fresh;
        draft.value = fresh.raw;
        queued.value = null;
        return;
      }
      if (choice === "both") {
        const result = await api.saveCapture(bodyOf(item.content), []);
        await removeQueue(item.id);
        queued.value = null;
        pushToast("Your version was saved as a new note");
        navigate({ name: "note", path: result.path });
        return;
      }

      const fresh = await api.note(path);
      await api.saveNote(path, item.content, fresh.sha);
      await removeQueue(item.id);
      const updated = await api.note(path);
      note.value = updated;
      draft.value = updated.raw;
      queued.value = null;
      conflict.value = false;
      pushToast("Your version is saved");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  const remove = async () => {
    if (!confirming.value) {
      confirming.value = true;
      return;
    }
    await api.deleteNote(path);
    pushToast("Moved to trash");
    navigate({ name: "digest" });
  };

  const download = async (format: "md" | "html") => {
    const result = await api.exportNote(path, format);
    const blob = new Blob([result.text], { type: result.media });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = result.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const rename = async () => {
    const target = newName.value.trim();
    if (!target) return;
    try {
      await api.renameNote(path, target);
      navigate({ name: "note", path: target });
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  const addAnnotation = async () => {
    if (!picked.value.trim()) return;
    await api.annotate(path, picked.value, comment.value);
    const data = await api.annotations(path);
    annotations.value = data.items;
    picked.value = "";
    comment.value = "";
    pushToast("Annotation saved");
  };

  const dropAnnotation = async (id: number) => {
    await api.deleteAnnotation(id);
    annotations.value = annotations.value.filter((item) => item.id !== id);
  };

  const saveProperty = async (name: string, kind: string, raw: string) => {
    let value: unknown = raw;
    if (kind === "checkbox") value = propChecked.value[name] ?? false;
    if (kind === "multi-select") {
      value = raw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
    }
    try {
      await api.setProperty(path, name, value);
      const [fresh, freshProps] = await Promise.all([
        api.note(path),
        api.properties(path),
      ]);
      note.value = fresh;
      draft.value = fresh.raw;
      syncProperties(freshProps);
      pushToast("Property saved");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  return {
    note,
    links,
    related,
    draft,
    mode,
    conflict,
    error,
    newName,
    confirming,
    vault,
    tagInput,
    annotations,
    picked,
    comment,
    props,
    propDrafts,
    propChecked,
    offlineCopy,
    queued,
    status,
    save,
    resolveQueued,
    remove,
    download,
    rename,
    addAnnotation,
    dropAnnotation,
    saveProperty,
  };
}
