import { useReaderActions } from "./reader/use-reader-actions";
import { useReaderData } from "./reader/use-reader-data";
import {
  useReaderSelection,
  useReaderSelectionState,
} from "./reader/use-reader-selection";
import type { ReaderController } from "./reader/types";

export type { ReaderController, ReaderRect } from "./reader/types";

export function useReader(path: string): ReaderController {
  const selectionState = useReaderSelectionState();
  const data = useReaderData(path, selectionState);
  const selection = useReaderSelection(selectionState);
  const actions = useReaderActions(path, data, selectionState);

  return {
    note: data.note,
    highlights: data.highlights,
    pages: data.pages,
    error: data.error,
    picked: selection.picked,
    pickedPage: selection.pickedPage,
    pickedStart: selection.pickedStart,
    pickedEnd: selection.pickedEnd,
    pickedRects: selection.pickedRects,
    comment: selection.comment,
    commentOpen: selection.commentOpen,
    progress: data.progress,
    savedAs: data.savedAs,
    pdfFallback: data.pdfFallback,
    selectText: selection.selectText,
    selectPdf: selection.selectPdf,
    saveHighlight: actions.saveHighlight,
    updateStatus: actions.updateStatus,
    makeNote: actions.makeNote,
    schedule: actions.schedule,
  };
}
