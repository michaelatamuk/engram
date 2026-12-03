import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { Highlight, NoteResponse, PdfPage } from "../../api/types";
import type { ReaderData, ReaderSelectionState } from "./types";

export function useReaderData(
  path: string,
  selection: ReaderSelectionState,
): ReaderData {
  const note = useSignal<NoteResponse | null>(null);
  const highlights = useSignal<Highlight[]>([]);
  const pages = useSignal<PdfPage[]>([]);
  const error = useSignal("");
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
      if (event.key === "h" && selection.picked.value) {
        event.preventDefault();
        selection.commentOpen.value = true;
        window.setTimeout(
          () => document.querySelector<HTMLInputElement>(".hl-comment")?.focus(),
          0,
        );
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return { note, highlights, pages, error, progress, savedAs, pdfFallback };
}
