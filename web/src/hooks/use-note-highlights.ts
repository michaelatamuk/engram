import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Highlight } from "../api/types";
import { pushToast } from "../store";

export type NoteHighlights = {
  highlights: Signal<Highlight[]>;
  picked: Signal<string>;
  comment: Signal<string>;
  addHighlight: () => Promise<void>;
  dropHighlight: (id: number) => Promise<void>;
};

export function useNoteHighlights(path: string): NoteHighlights {
  const highlights = useSignal<Highlight[]>([]);
  const picked = useSignal("");
  const comment = useSignal("");

  useEffect(() => {
    if (!path) return;
    let cancelled = false;

    picked.value = "";
    comment.value = "";

    api
      .noteHighlights(path)
      .then((data) => {
        if (!cancelled) highlights.value = data.items;
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, [path]);

  const addHighlight = async () => {
    if (!picked.value.trim()) return;
    await api.addHighlight(path, picked.value, comment.value);
    const data = await api.noteHighlights(path);
    highlights.value = data.items;
    picked.value = "";
    comment.value = "";
    pushToast("Highlight saved");
  };

  const dropHighlight = async (id: number) => {
    await api.deleteHighlight(id);
    highlights.value = highlights.value.filter((item) => item.id !== id);
  };

  return {
    highlights,
    picked,
    comment,
    addHighlight,
    dropHighlight,
  };
}
