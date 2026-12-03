import { useEffect, useRef, useState } from "preact/hooks";
import type { PDFDocumentProxy, RenderTask } from "pdfjs-dist";

import { messageOf, type PdfModule } from "./shared";

type TextLayerInstance = InstanceType<PdfModule["TextLayer"]>;

interface PageRenderOptions {
  doc: PDFDocumentProxy;
  pdfjs: PdfModule;
  pageNumber: number;
  eager: boolean;
  onFailure: (message: string, pageNumber: number) => void;
}

export function usePageRender({
  doc,
  pdfjs,
  pageNumber,
  eager,
  onFailure,
}: PageRenderOptions) {
  const holder = useRef<HTMLElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const textHost = useRef<HTMLDivElement>(null);
  const pageText = useRef("");
  const failureRef = useRef(onFailure);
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

  return {
    holder,
    canvas,
    textHost,
    pageText,
    visible,
    size,
    pageError,
  };
}
