import type { Highlight } from "../../api/types";
import type { ReaderController } from "../../hooks/use-reader";
import { PdfReader } from "./pdf/reader";

function highlighted(text: string, highlights: Highlight[], page?: number) {
  const ranges = highlights
    .filter(
      (item) =>
        !item.orphaned &&
        item.start_off !== null &&
        item.end_off !== null &&
        (page === undefined ? item.page === null : item.page === page),
    )
    .sort((a, b) => (a.start_off ?? 0) - (b.start_off ?? 0));

  const parts: unknown[] = [];
  let cursor = 0;
  for (const item of ranges) {
    const start = Math.max(item.start_off ?? 0, cursor);
    const end = Math.min(item.end_off ?? 0, text.length);
    if (end <= start) continue;
    if (start > cursor) parts.push(text.slice(cursor, start));
    parts.push(
      <mark
        class={`hl ${item.color}`}
        key={item.id}
        title={item.comment}
        role="note"
        // biome-ignore lint/a11y/noNoninteractiveTabindex: highlights are focusable so keyboard users can read the annotation text.
        tabIndex={0}
        aria-label={`Highlight: ${item.quote}. ${item.comment}`}
      >
        {text.slice(start, end)}
      </mark>,
    );
    cursor = end;
  }
  if (cursor < text.length) parts.push(text.slice(cursor));
  return parts;
}

export function ReaderBody({
  path,
  controller,
}: {
  path: string;
  controller: ReaderController;
}) {
  const { note, highlights, pages, pdfFallback, selectText, selectPdf } =
    controller;
  const article = note.value;
  const raw = article?.text ?? "";
  const heading = raw.match(/^#\s+(.+?)\s*\n+/);
  const body = heading ? raw.slice(heading[0].length) : raw;
  const title =
    heading?.[1] ||
    article?.title ||
    path.split("/").pop()?.replace(/\.md$/, "") ||
    "Reading";
  const shift = heading ? heading[0].length : 0;
  const shifted = highlights.value.map((item) => {
    if (!shift || item.start_off == null || item.end_off == null) {
      return item;
    }
    return {
      ...item,
      start_off: Math.max(0, item.start_off - shift),
      end_off: Math.max(0, item.end_off - shift),
    };
  });
  const isPdf = path.toLowerCase().endsWith(".pdf");

  return (
    <>
      {article && !isPdf ? (
        <article
          class="reader-article"
          aria-label="Reading text"
          onMouseUp={(event) =>
            selectText(null, body, event.currentTarget as HTMLElement)
          }
          onKeyUp={(event) => {
            if (event.shiftKey) {
              selectText(null, body, event.currentTarget as HTMLElement);
            }
          }}
          // biome-ignore lint/a11y/noNoninteractiveTabindex: focusable read-only region for keyboard text selection.
          tabIndex={0}
        >
          <h1>{title}</h1>
          {article.url ? (
            <p class="muted">
              <a href={article.url} target="_blank" rel="noreferrer">
                Original page
              </a>
              {article.author ? ` · ${article.author}` : ""}
            </p>
          ) : null}
          <p class="reader-hint">Select a passage to highlight it.</p>
          <div class="reader-text">
            {highlighted(body, shifted)}
          </div>
        </article>
      ) : null}

      {isPdf && !pdfFallback.value ? (
        <PdfReader
          path={path}
          highlights={highlights.value}
          onSelect={selectPdf}
          onFallback={(message) => {
            pdfFallback.value = message;
          }}
        />
      ) : null}

      {isPdf && pdfFallback.value ? (
        <>
          <div class="panel warning">
            <h2>Showing extracted text</h2>
            <p class="muted">
              The PDF canvas could not be used: {pdfFallback.value}
            </p>
          </div>
          {pages.value.length > 0 ? (
            <div class="pdf-reader pdf-fallback">
              {pages.value.map((page, index) => (
                <section
                  class="pdf-page"
                  key={page.page}
                  data-page={page.page}
                  aria-label={`Page ${page.page}`}
                  style={index > 2 ? "content-visibility:auto" : undefined}
                  onMouseUp={(event) =>
                    selectText(
                      page.page,
                      page.text,
                      event.currentTarget as HTMLElement,
                    )
                  }
                  onKeyUp={(event) => {
                    if (event.shiftKey) {
                      selectText(
                        page.page,
                        page.text,
                        event.currentTarget as HTMLElement,
                      );
                    }
                  }}
                  // biome-ignore lint/a11y/noNoninteractiveTabindex: focusable read-only region for keyboard text selection.
                  tabIndex={0}
                >
                  <span class="page-label">page {page.page}</span>
                  <div class="reader-text">
                    {highlighted(page.text, highlights.value, page.page)}
                  </div>
                </section>
              ))}
            </div>
          ) : (
            <p class="muted">
              No extracted text is available for this PDF, so there is nothing
              to select. Check the browser console for the PDF.js error.
            </p>
          )}
        </>
      ) : null}
    </>
  );
}
