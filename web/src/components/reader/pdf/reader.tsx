import type { Highlight } from "../../../api/types";
import { usePdfDocument } from "../../../hooks/use-pdf-document";
import { PdfPage } from "./page";
import type { PdfSelection } from "./shared";

export { loadPdfRuntime } from "../../../hooks/use-pdf-document";
export type { PdfRect, PdfSelection } from "./shared";

interface PdfReaderProps {
  path: string;
  highlights: Highlight[];
  onSelect: (selection: PdfSelection) => void;
  onFallback: (message: string) => void;
}

export function PdfReader({
  path,
  highlights,
  onSelect,
  onFallback,
}: PdfReaderProps) {
  const { pdfjs, doc, pageCount, status, failure, reportPageFailure } =
    usePdfDocument(path, onFallback);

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
              onFailure={reportPageFailure}
            />
          ))
        : null}
    </div>
  );
}
