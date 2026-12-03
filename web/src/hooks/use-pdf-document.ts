import { useEffect, useRef, useState } from "preact/hooks";
import type { PDFDocumentProxy } from "pdfjs-dist";

import {
  fileUrl,
  messageOf,
  type PdfModule,
} from "../components/reader/pdf/shared";

type WorkerAsset = { default: string };
export type PdfRuntime = { pdfjs: PdfModule; workerUrl: string };

let runtime: Promise<PdfRuntime> | null = null;

/**
 * PDF.js and its worker are both lazy: the reader costs nothing until a PDF
 * is opened. A failed worker must be visible, not a silently blank page.
 */
export function loadPdfRuntime(): Promise<PdfRuntime> {
  if (runtime) return runtime;
  runtime = Promise.all([
    import("pdfjs-dist"),
    import("pdfjs-dist/build/pdf.worker.min.mjs?url"),
  ])
    .then(([pdfjs, worker]) => {
      const workerUrl = (worker as WorkerAsset).default;
      if (!workerUrl) {
        throw new Error("PDF.js worker URL is empty");
      }
      pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;
      return { pdfjs, workerUrl };
    })
    .catch((cause: unknown) => {
      runtime = null;
      throw cause;
    });
  return runtime;
}

export type PdfDocumentState = {
  pdfjs: PdfModule | null;
  doc: PDFDocumentProxy | null;
  pageCount: number;
  status: string;
  failure: string;
  reportPageFailure: (message: string, pageNumber: number) => void;
};

export function usePdfDocument(
  path: string,
  onFallback: (message: string) => void,
): PdfDocumentState {
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null);
  const [pdfjs, setPdfjs] = useState<PdfModule | null>(null);
  const [pageCount, setPageCount] = useState(0);
  const [status, setStatus] = useState("Starting PDF.js…");
  const [failure, setFailure] = useState("");
  const fallbackRef = useRef(onFallback);
  fallbackRef.current = onFallback;

  useEffect(() => {
    let cancelled = false;
    let loadingTask: { destroy: () => Promise<void> } | null = null;
    setDoc(null);
    setPdfjs(null);
    setPageCount(0);
    setFailure("");
    setStatus("Starting PDF.js…");

    loadPdfRuntime()
      .then(async (module) => {
        if (cancelled) return;
        console.info("[pdf] worker", module.workerUrl);
        setPdfjs(module.pdfjs);
        setStatus("Loading PDF…");
        const task = module.pdfjs.getDocument({ url: fileUrl(path) });
        loadingTask = task;
        task.onProgress = (progress: { loaded: number; total: number }) => {
          if (!cancelled && progress.total) {
            setStatus(
              `Loading PDF… ${Math.round(
                (progress.loaded / progress.total) * 100,
              )}%`,
            );
          }
        };
        const loaded = await task.promise;
        if (cancelled) {
          void task.destroy();
          return;
        }
        setDoc(loaded);
        setPageCount(loaded.numPages);
        setStatus("");
      })
      .catch((cause: unknown) => {
        if (cancelled) return;
        const message = messageOf(cause);
        console.error("[pdf] could not start the reader", cause);
        setFailure(message);
        setStatus("");
        fallbackRef.current(message);
      });

    return () => {
      cancelled = true;
      if (loadingTask) void loadingTask.destroy();
    };
  }, [path]);

  function reportPageFailure(message: string, pageNumber: number) {
    if (pageNumber === 1) {
      console.error("[pdf] first page failed; using the text fallback", message);
      setFailure(message);
      fallbackRef.current(message);
    }
  }

  return { pdfjs, doc, pageCount, status, failure, reportPageFailure };
}
