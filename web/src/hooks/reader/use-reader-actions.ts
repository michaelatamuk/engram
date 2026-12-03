import { api } from "../../api/client";
import type { Highlight } from "../../api/types";
import { navigate, pushToast } from "../../store";
import type {
  ReaderActions,
  ReaderData,
  ReaderSelectionState,
} from "./types";

export function useReaderActions(
  path: string,
  data: ReaderData,
  selection: ReaderSelectionState,
): ReaderActions {
  const { highlights, savedAs } = data;
  const {
    picked,
    pickedPage,
    pickedStart,
    pickedEnd,
    pickedRects,
    comment,
    commentOpen,
  } = selection;

  function saveHighlight() {
    if (!picked.value) return;
    api
      .addHighlightWithMeta(
        path,
        picked.value,
        comment.value,
        pickedStart.value,
        pickedEnd.value,
        pickedPage.value,
        pickedRects.value,
      )
      .then(() => api.noteHighlights(path))
      .then((result) => {
        highlights.value = result.items;
        picked.value = "";
        comment.value = "";
        commentOpen.value = false;
        pushToast("Highlight saved");
      })
      .catch((cause: unknown) =>
        pushToast(cause instanceof Error ? cause.message : String(cause)),
      );
  }

  async function updateStatus(status: "unread" | "reading" | "done") {
    await api.setReadingStatus(path, status);
    savedAs.value = status;
    pushToast(`Marked ${status}`);
  }

  async function makeNote(item: Highlight) {
    const result = await api.highlightToNote(item.id);
    pushToast("Highlight note created");
    navigate({ name: "note", path: result.path });
  }

  async function schedule(item: Highlight) {
    await api.addReview(item.id);
    pushToast("Added to reviews");
  }

  return { saveHighlight, updateStatus, makeNote, schedule };
}
