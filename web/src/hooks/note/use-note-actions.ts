import { api } from "../../api/client";
import { bodyOf } from "../../lib/note-text";
import { cacheNote, isOfflineError } from "../../lib/offline";
import { navigate, pushToast } from "../../store";
import type { NoteQueue } from "../use-note-queue";
import type { NoteActions, NoteSignals } from "./types";

export function useNoteActions(
  path: string,
  signals: NoteSignals,
  queue: NoteQueue,
): NoteActions {
  const { note, draft, mode, conflict, error, newName, confirming } = signals;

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
    save,
    resolveQueued,
    remove,
    download,
    rename,
  };
}
