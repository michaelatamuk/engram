import { useEffect, useRef, useState } from "preact/hooks";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";

import type { Highlight } from "../api/types";
import { PdfOverlay } from "./pdf-overlay";
import {
  messageOf,
  type PdfModule,
  type PdfRect,
  type PdfSelection,
} from "./pdf-shared";

type TextLayerInstance = InstanceType<PdfModule["TextLayer"]>;

function normalized(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

interface PdfPageProps {
  doc: PDFDocumentProxy;
  pdfjs: PdfModule;
  pageNumber: number;
  eager: boolean;
  highlights: Highlight[];
  onSelect: (selection: PdfSelection) => void;
  onFailure: (message: string, pageNumber: number) => void;
}

export function PdfPage({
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
        <PdfOverlay pageNumber={pageNumber} highlights={highlights} />
      </div>
    </section>
  );
}
