import { useRef } from "preact/hooks";
import type { PDFDocumentProxy } from "pdfjs-dist";

import type { Highlight } from "../../../api/types";
import { PdfOverlay } from "./overlay";
import { readSelection } from "./selection";
import type { PdfModule, PdfSelection } from "./shared";
import { usePageRender } from "./use-page-render";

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
  const frame = useRef<HTMLDivElement>(null);
  const selectRef = useRef(onSelect);
  selectRef.current = onSelect;
  const { holder, canvas, textHost, pageText, visible, size, pageError } =
    usePageRender({ doc, pdfjs, pageNumber, eager, onFailure });

  function reportSelection() {
    const selection = readSelection(
      window.getSelection(),
      frame.current,
      pageText.current,
      pageNumber,
    );
    if (selection) selectRef.current(selection);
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
