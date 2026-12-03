import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type {
  Highlight,
  LinksResponse,
  NoteProperties,
  NoteResponse,
  RelatedHit,
  Stats,
} from "../api/types";
import {
  cacheNote,
  cachedNote,
  isOfflineError,
  type QueueItem,
  type SyncState,
} from "../lib/offline";
import { bodyOf } from "../lib/note-text";
import { navigate, pushToast } from "../store";
import { useNoteHighlights } from "./use-note-highlights";
import { useNoteProperties } from "./use-note-properties";
import { useNoteQueue } from "./use-note-queue";

export { headings, readingMinutes } from "../lib/note-text";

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
  highlights: Signal<Highlight[]>;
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
  addHighlight: () => Promise<void>;
  dropHighlight: (id: number) => Promise<void>;
  saveProperty: (name: string, kind: string, raw: string) => Promise<void>;
};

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

  const queue = useNoteQueue(path);
  const highlights = useNoteHighlights(path);
  const properties = useNoteProperties(path, note, draft);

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
          queue.offlineCopy.value = true;
          error.value = "";
        } else {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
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

    return () => {
      cancelled = true;
    };
  }, [path]);

  const save = async () => {
    const current = note.value;
    if (!current) return;
    try {
      await api.saveNote(path, draft.value, current.sha);
      const fresh = await api.note(path);
      note.value = fresh;
      draft.value = fresh.raw;
      conflict.value = false;
      queue.offlineCopy.value = false;
      queue.clear();
      mode.value = "view";
      void cacheNote(fresh);
      pushToast("Saved");
    } catch (cause) {
      if (isOfflineError(cause)) {
        await queue.enqueue(current, draft.value);
        const offlineNote = {
          ...current,
          raw: draft.value,
          text: bodyOf(draft.value),
        };
        note.value = offlineNote;
        void cacheNote(offlineNote);
        queue.offlineCopy.value = true;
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
    const item = queue.queued.value;
    if (!item) return;
    try {
      if (choice === "theirs") {
        await queue.drop(item.id);
        const fresh = await api.note(path);
        note.value = fresh;
        draft.value = fresh.raw;
        queue.clear();
        return;
      }
      if (choice === "both") {
        const result = await api.saveCapture(bodyOf(item.content), []);
        await queue.drop(item.id);
        queue.clear();
        pushToast("Your version was saved as a new note");
        navigate({ name: "note", path: result.path });
        return;
      }

      const fresh = await api.note(path);
      await api.saveNote(path, item.content, fresh.sha);
      await queue.drop(item.id);
      const updated = await api.note(path);
      note.value = updated;
      draft.value = updated.raw;
      queue.clear();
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
    highlights: highlights.highlights,
    picked: highlights.picked,
    comment: highlights.comment,
    props: properties.props,
    propDrafts: properties.propDrafts,
    propChecked: properties.propChecked,
    offlineCopy: queue.offlineCopy,
    queued: queue.queued,
    status: queue.status,
    save,
    resolveQueued,
    remove,
    download,
    rename,
    addHighlight: highlights.addHighlight,
    dropHighlight: highlights.dropHighlight,
    saveProperty: properties.saveProperty,
  };
}
