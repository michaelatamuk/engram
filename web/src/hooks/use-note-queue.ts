import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import type { NoteResponse } from "../api/types";
import {
  enqueueSave,
  queueFor,
  removeQueue,
  syncStatus,
  type QueueItem,
  type SyncState,
} from "../lib/offline";

export type NoteQueue = {
  queued: Signal<QueueItem | null>;
  offlineCopy: Signal<boolean>;
  status: () => SyncState;
  enqueue: (note: NoteResponse, content: string) => Promise<QueueItem>;
  clear: () => void;
  drop: (id: string) => Promise<void>;
};

export function useNoteQueue(path: string): NoteQueue {
  const queued = useSignal<QueueItem | null>(null);
  const offlineCopy = useSignal(false);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;

    offlineCopy.value = false;
    void queueFor(path).then((item) => {
      if (!cancelled) queued.value = item;
    });

    return () => {
      cancelled = true;
    };
  }, [path]);

  const status = (): SyncState =>
    syncStatus.value[path] ?? (queued.value ? "pending" : "synced");

  const enqueue = async (
    note: NoteResponse,
    content: string,
  ): Promise<QueueItem> => {
    const item = await enqueueSave(note, content);
    queued.value = item;
    return item;
  };

  return {
    queued,
    offlineCopy,
    status,
    enqueue,
    clear: () => {
      queued.value = null;
    },
    drop: async (id: string) => {
      await removeQueue(id);
    },
  };
}
