import { useEffect, useRef, useState } from "preact/hooks";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";

import type { Annotation } from "../api/types";

export type PdfRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type PdfSelection = {
  quote: string;
  page: number;
  start: number;
  end: number;
  rects: PdfRect[];
};

type PdfModule = typeof import("pdfjs-dist");
type TextLayerInstance = InstanceType<PdfModule["TextLayer"]>;

type WorkerAsset = { default: string };
type PdfRuntime = { pdfjs: PdfModule; workerUrl: string };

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

function messageOf(cause: unknown): string {
  return cause instanceof Error ? cause.message : String(cause);
}

function normalized(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

function rectOf(value: Record<string, unknown>): PdfRect | null {
  const x = Number(value.x);
  const y = Number(value.y);
  const width = Number(value.width);
  const height = Number(value.height);
  if (![x, y, width, height].every(Number.isFinite)) return null;
  if (width <= 0 || height <= 0) return null;
  return { x, y, width, height };
}

function rectStyle(rect: PdfRect): string {
  const percent = (value: number) => `${(value * 100).toFixed(3)}%`;
  return `left:${percent(rect.x)};top:${percent(rect.y)};width:${percent(
    rect.width,
  )};height:${percent(rect.height)}`;
}

function fileUrl(path: string): string {
  return `/api/file?path=${encodeURIComponent(path)}`;
}

interface PdfPageProps {
  doc: PDFDocumentProxy;
  pdfjs: PdfModule;
  pageNumber: number;
  eager: boolean;
  highlights: Annotation[];
  onSelect: (selection: PdfSelection) => void;
  onFailure: (message: string, pageNumber: number) => void;
}

function PdfPage({
  doc,
  pdfjs,
  pageNumber,
  eager,
  highlights,
  onSelect,
  onFailure,
}: PdfPageProps) {
  const holder = useRef<HTMLElement>(null);
  const frame = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const textHost = useRef<HTMLDivElement>(null);
  const pageText = useRef("");
  const selectRef = useRef(onSelect);
  const failureRef = useRef(onFailure);
  selectRef.current = onSelect;
  failureRef.current = onFailure;
  const [visible, setVisible] = useState(eager);
  const [width, setWidth] = useState(0);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const [pageError, setPageError] = useState("");

  useEffect(() => {
    if (visible) return;
    const element = holder.current;
    if (!element) return;
    if (!("IntersectionObserver" in window)) {
      setVisible(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setVisible(true);
          observer.disconnect();
        }
      },
      { rootMargin: "700px 0px" },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [visible]);

  useEffect(() => {
    if (!visible) return;
    const element = holder.current;
    if (!element) return;
    const measure = () => {
      const next = Math.floor(element.clientWidth);
      if (next > 0) setWidth(next);
    };
    measure();
    if (!("ResizeObserver" in window)) return;
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, [visible]);

  useEffect(() => {
    if (!visible || width === 0) return;
    let cancelled = false;
    let renderTask: RenderTask | null = null;
    let layer: TextLayerInstance | null = null;

    const draw = async () => {
      try {
        const page = await doc.getPage(pageNumber);
        if (cancelled) return;
        const base = page.getViewport({ scale: 1 });
        const scale = Math.min(Math.max(width - 2, 240) / base.width, 2.5);
        const viewport = page.getViewport({ scale });
        const target = canvas.current;
        const host = textHost.current;
        if (!target || !host) return;

        const ratio = Math.min(window.devicePixelRatio || 1, 2);
        target.width = Math.max(1, Math.floor(viewport.width * ratio));
        target.height = Math.max(1, Math.floor(viewport.height * ratio));
        target.style.width = `${viewport.width}px`;
        target.style.height = `${viewport.height}px`;
        host.replaceChildren();
        host.style.setProperty("--total-scale-factor", String(viewport.scale));
        host.style.width = `${viewport.width}px`;
        host.style.height = `${viewport.height}px`;

        renderTask = page.render({
          canvas: target,
          viewport,
          transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0],
        });
        await renderTask.promise;
        if (cancelled) return;

        const content = await page.getTextContent();
        if (cancelled) return;
        layer = new pdfjs.TextLayer({
          textContentSource: content,
          container: host,
          viewport,
        });
        await layer.render();
        if (cancelled) return;

        pageText.current = content.items
          .map((item) => ("str" in item ? item.str : ""))
          .join(" ");
        setSize({ width: viewport.width, height: viewport.height });
        setPageError("");
      } catch (cause) {
        if (cancelled) return;
        // Cancellation is normal when the page scrolls away or resizes.
        if (messageOf(cause).includes("cancelled")) return;
        const message = messageOf(cause);
        console.error(`[pdf] page ${pageNumber} failed`, cause);
        setPageError(message);
        failureRef.current(message, pageNumber);
      }
    };

    void draw();
    return () => {
      cancelled = true;
      renderTask?.cancel();
      layer?.cancel();
    };
  }, [doc, pdfjs, pageNumber, visible, width]);

  function reportSelection() {
    const selection = window.getSelection();
    const frameElement = frame.current;
    if (!selection || selection.isCollapsed || selection.rangeCount === 0) return;
    if (!frameElement) return;
    const quote = normalized(selection.toString());
    if (!quote) return;

    const base = frameElement.getBoundingClientRect();
    if (base.width === 0 || base.height === 0) return;
    const rects: PdfRect[] = [];
    for (const client of selection.getRangeAt(0).getClientRects()) {
      const left = Math.max(client.left, base.left);
      const right = Math.min(client.right, base.right);
      const top = Math.max(client.top, base.top);
      const bottom = Math.min(client.bottom, base.bottom);
      if (right - left < 1 || bottom - top < 1) continue;
      rects.push({
        x: (left - base.left) / base.width,
        y: (top - base.top) / base.height,
        width: (right - left) / base.width,
        height: (bottom - top) / base.height,
      });
    }
    if (rects.length === 0) return;

    const haystack = normalized(pageText.current);
    const start = haystack.indexOf(quote);
    selectRef.current({
      quote,
      page: pageNumber,
      start: Math.max(start, 0),
      end: start < 0 ? quote.length : start + quote.length,
      rects,
    });
  }

  const visibleHighlights = highlights.filter(
    (item) =>
      item.page === pageNumber &&
      Array.isArray(item.rects) &&
      item.rects.length > 0,
  );

  return (
    <section
      class="pdf-sheet"
      data-page={pageNumber}
      data-rendered={visible ? "true" : "false"}
      aria-label={`Page ${pageNumber}`}
      ref={holder}
      // biome-ignore lint/a11y/noNoninteractiveTabindex: focusable read-only region for keyboard text selection.
      tabIndex={0}
      onMouseUp={reportSelection}
      onKeyUp={(event) => {
        if (event.shiftKey) reportSelection();
      }}
    >
      <span class="page-label">page {pageNumber}</span>
      {pageError ? (
        <p class="pdf-page-error" role="alert">
          Page {pageNumber} could not be drawn: {pageError}
        </p>
      ) : null}
      <div
        class="pdf-page-frame"
        ref={frame}
        style={
          size.width > 0
            ? `width:${size.width}px;height:${size.height}px`
            : "width:100%;min-height:520px"
        }
      >
        {visible ? (
          <canvas class="pdf-canvas" ref={canvas} aria-label={`Page ${pageNumber}`} />
        ) : (
          <div class="pdf-page-placeholder" aria-hidden="true">
            page {pageNumber}
          </div>
        )}
        <div class="pdf-text-layer textLayer" ref={textHost} />
        {visibleHighlights.map((item) => (
          <div class="pdf-highlight-layer" key={item.id} aria-hidden="true">
            {item.rects.map((raw, index) => {
              const rect = rectOf(raw);
              if (!rect) return null;
              return (
                <span
                  class={`pdf-highlight ${item.color}`}
                  key={`${item.id}-${index}`}
                  style={rectStyle(rect)}
                  title={item.comment || item.quote}
                />
              );
            })}
          </div>
        ))}
      </div>
    </section>
  );
}

interface PdfReaderProps {
  path: string;
  highlights: Annotation[];
  onSelect: (selection: PdfSelection) => void;
  onFallback: (message: string) => void;
}

export function PdfReader({
  path,
  highlights,
  onSelect,
  onFallback,
}: PdfReaderProps) {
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

  function pageFailure(message: string, pageNumber: number) {
    if (pageNumber === 1) {
      console.error("[pdf] first page failed; using the text fallback", message);
      setFailure(message);
      fallbackRef.current(message);
    }
  }

  if (failure) {
    return (
      <div class="panel warning">
        <h2>PDF.js could not draw this document</h2>
        <p class="muted">{failure}</p>
      </div>
    );
  }

  return (
    <div class="pdf-reader" data-pdf-reader>
      {status ? <p class="pdf-status muted">{status}</p> : null}
      {doc && pdfjs
        ? Array.from({ length: pageCount }, (_, index) => (
            <PdfPage
              key={`${path}-${index + 1}`}
              doc={doc}
              pdfjs={pdfjs}
              pageNumber={index + 1}
              eager={index < 3}
              highlights={highlights}
              onSelect={onSelect}
              onFailure={pageFailure}
            />
          ))
        : null}
    </div>
  );
}
