import { useSignal } from "@preact/signals";

import type { PdfSelection } from "../../components/reader/pdf/reader";
import type {
  ReaderRect,
  ReaderSelection,
  ReaderSelectionState,
} from "./types";

export function useReaderSelectionState(): ReaderSelectionState {
  const picked = useSignal("");
  const pickedPage = useSignal<number | null>(null);
  const pickedStart = useSignal<number | null>(null);
  const pickedEnd = useSignal<number | null>(null);
  const pickedRects = useSignal<ReaderRect[]>([]);
  const comment = useSignal("");
  const commentOpen = useSignal(false);

  return {
    picked,
    pickedPage,
    pickedStart,
    pickedEnd,
    pickedRects,
    comment,
    commentOpen,
  };
}

export function useReaderSelection(
  state: ReaderSelectionState,
): ReaderSelection {
  const { picked, pickedPage, pickedStart, pickedEnd, pickedRects, commentOpen } =
    state;

  function selectText(page: number | null, text: string, element: HTMLElement) {
    const selection = window.getSelection();
    const quote = selection?.toString().trim() ?? "";
    if (!quote) return;
    const start = text.indexOf(quote);
    if (start < 0) return;
    picked.value = quote;
    pickedPage.value = page;
    pickedStart.value = start;
    pickedEnd.value = start + quote.length;

    const rects: ReaderRect[] = [];
    if (page !== null && selection && selection.rangeCount > 0) {
      const base = element.getBoundingClientRect();
      for (const rect of selection.getRangeAt(0).getClientRects()) {
        if (!base.width || !base.height) continue;
        rects.push({
          x: (rect.left - base.left) / base.width,
          y: (rect.top - base.top) / base.height,
          width: rect.width / base.width,
          height: rect.height / base.height,
        });
      }
    }
    pickedRects.value = rects;
    commentOpen.value = false;
  }

  function selectPdf(selection: PdfSelection) {
    if (!selection.quote) return;
    picked.value = selection.quote;
    pickedPage.value = selection.page;
    pickedStart.value = selection.start;
    pickedEnd.value = selection.end;
    pickedRects.value = selection.rects;
    commentOpen.value = false;
  }

  return {
    ...state,
    selectText,
    selectPdf,
  };
}
