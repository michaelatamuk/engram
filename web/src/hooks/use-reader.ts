import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Highlight, NoteResponse, PdfPage } from "../api/types";
import type { PdfSelection } from "../components/reader/pdf/reader";
import { navigate, pushToast } from "../store";

export type ReaderRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type ReaderController = {
  note: Signal<NoteResponse | null>;
  highlights: Signal<Highlight[]>;
  pages: Signal<PdfPage[]>;
  error: Signal<string>;
  picked: Signal<string>;
  pickedPage: Signal<number | null>;
  pickedStart: Signal<number | null>;
  pickedEnd: Signal<number | null>;
  pickedRects: Signal<ReaderRect[]>;
  comment: Signal<string>;
  commentOpen: Signal<boolean>;
  progress: Signal<number>;
  savedAs: Signal<string>;
  pdfFallback: Signal<string>;
  selectText: (page: number | null, text: string, element: HTMLElement) => void;
  selectPdf: (selection: PdfSelection) => void;
  saveHighlight: () => void;
  updateStatus: (status: "unread" | "reading" | "done") => Promise<void>;
  makeNote: (item: Highlight) => Promise<void>;
  schedule: (item: Highlight) => Promise<void>;
};

export function useReader(path: string): ReaderController {
  const note = useSignal<NoteResponse | null>(null);
  const highlights = useSignal<Highlight[]>([]);
  const pages = useSignal<PdfPage[]>([]);
  const error = useSignal("");
  const picked = useSignal("");
  const pickedPage = useSignal<number | null>(null);
  const pickedStart = useSignal<number | null>(null);
  const pickedEnd = useSignal<number | null>(null);
  const pickedRects = useSignal<ReaderRect[]>([]);
  const comment = useSignal("");
  const commentOpen = useSignal(false);
  const progress = useSignal(0);
  const savedAs = useSignal("");
  const pdfFallback = useSignal("");

  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    const isPdf = path.toLowerCase().endsWith(".pdf");
    error.value = "";
    note.value = null;
    pages.value = [];
    pdfFallback.value = "";

    if (!isPdf) {
      api
        .note(path)
        .then((data) => {
          if (!cancelled) note.value = data;
        })
        .catch((cause: unknown) => {
          if (!cancelled) {
            error.value = cause instanceof Error ? cause.message : String(cause);
          }
        });
    }

    api
      .noteHighlights(path)
      .then((data) => {
        if (!cancelled) highlights.value = data.items;
      })
      .catch(() => undefined);

    if (isPdf) {
      api
        .pdf(path)
        .then((data) => {
          if (!cancelled) pages.value = data.pages;
        })
        .catch((cause: unknown) => {
          // The canvas is the primary reader; keep the extracted text for the
          // fallback and leave the failure visible in the console.
          console.warn("[reader] extracted PDF text unavailable", cause);
        });
    }

    const main = document.querySelector("main");
    const onScroll = () => {
      if (!main) return;
      const max = main.scrollHeight - main.clientHeight;
      progress.value = max > 0 ? Math.min(1, main.scrollTop / max) : 0;
    };
    main?.addEventListener("scroll", onScroll);
    return () => {
      cancelled = true;
      main?.removeEventListener("scroll", onScroll);
    };
  }, [path]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target?.tagName === "INPUT" || target?.tagName === "TEXTAREA") return;
      const main = document.querySelector("main");
      if (!main) return;
      if (event.key === "j") main.scrollBy({ top: 120, behavior: "smooth" });
      if (event.key === "k") main.scrollBy({ top: -120, behavior: "smooth" });
      if (event.key === "h" && picked.value) {
        event.preventDefault();
        commentOpen.value = true;
        window.setTimeout(
          () => document.querySelector<HTMLInputElement>(".hl-comment")?.focus(),
          0,
        );
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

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
      .then((data) => {
        highlights.value = data.items;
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

  return {
    note,
    highlights,
    pages,
    error,
    picked,
    pickedPage,
    pickedStart,
    pickedEnd,
    pickedRects,
    comment,
    commentOpen,
    progress,
    savedAs,
    pdfFallback,
    selectText,
    selectPdf,
    saveHighlight,
    updateStatus,
    makeNote,
    schedule,
  };
}
