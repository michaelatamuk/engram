import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type {
  LinksResponse,
  NoteResponse,
  RelatedHit,
  Stats,
} from "../../api/types";
import { cacheNote, cachedNote } from "../../lib/offline";
import type { NoteQueue } from "../use-note-queue";
import type { NoteMode, NoteSignals } from "./types";

const EMPTY_LINKS: LinksResponse = { backlinks: [], outgoing: [] };

export function useNoteSignals(): NoteSignals {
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
  };
}

export function useNoteData(
  path: string,
  signals: NoteSignals,
  queue: NoteQueue,
): void {
  const { note, links, related, draft, error, vault } = signals;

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
}
