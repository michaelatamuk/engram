import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Highlight, NoteResponse, PdfPage } from "../api/types";
import { PdfReader, type PdfSelection } from "../components/pdf-reader";
import { navigate, pushToast } from "../store";

function highlighted(
  text: string,
  highlights: Highlight[],
  page?: number,
) {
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

export function ReaderView({ path }: { path: string }) {
  const note = useSignal<NoteResponse | null>(null);
  const highlights = useSignal<Highlight[]>([]);
  const pages = useSignal<PdfPage[]>([]);
  const error = useSignal("");
  const picked = useSignal("");
  const pickedPage = useSignal<number | null>(null);
  const pickedStart = useSignal<number | null>(null);
  const pickedEnd = useSignal<number | null>(null);
  const pickedRects = useSignal<
    { x: number; y: number; width: number; height: number }[]
  >([]);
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

    const rects: { x: number; y: number; width: number; height: number }[] = [];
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

  const article = note.value;
  const body = article?.text ?? "";
  const isPdf = path.toLowerCase().endsWith(".pdf");
  const orphaned = highlights.value.filter((item) => item.orphaned);

  return (
    <div class="reader-page">
      <div class="reader-progress" aria-hidden="true">
        <span style={`width:${Math.round(progress.value * 100)}%`} />
      </div>

      <div class="reader-head">
        <p class="muted">{path}</p>
        <div class="toolbar">
          <button class="button ghost" type="button" onClick={() => updateStatus("unread")}>
            Unread
          </button>
          <button class="button ghost" type="button" onClick={() => updateStatus("reading")}>
            Reading
          </button>
          <button class="button ghost" type="button" onClick={() => updateStatus("done")}>
            Done
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => navigate({ name: "note", path })}
          >
            Edit source
          </button>
        </div>
        {savedAs.value ? <p class="muted">Status: {savedAs.value}</p> : null}
      </div>

      {error.value ? (
        <div class="panel warning">
          <h2>Could not read this item</h2>
          <p class="muted">{error.value}</p>
        </div>
      ) : null}

      {picked.value || commentOpen.value ? (
        <div class="panel highlight-bar">
          <blockquote>“{picked.value}”</blockquote>
          <div class="toolbar">
            <input
              class="hl-comment"
              value={comment.value}
              placeholder="Comment (optional)"
              aria-label="Highlight comment"
              onInput={(event) => {
                comment.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button class="button" type="button" onClick={saveHighlight}>
              Highlight
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                picked.value = "";
                commentOpen.value = false;
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}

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
          <h1>{article.title || path.split("/").pop()?.replace(/\.md$/, "")}</h1>
          {article.url ? (
            <p class="muted">
              <a href={article.url} target="_blank" rel="noreferrer">
                Original page
              </a>
              {article.author ? ` · ${article.author}` : ""}
            </p>
          ) : null}
          <div class="reader-text">
            {highlighted(body, highlights.value)}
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

      <aside class="panel reader-highlights">
        <h2>Highlights ({highlights.value.length})</h2>
        {highlights.value.length === 0 ? (
          <p class="muted">
            Select text and press <kbd>h</kbd> to keep it.
          </p>
        ) : (
          highlights.value.map((item) => (
            <div class="highlight-item" key={item.id}>
              <blockquote>“{item.quote}”</blockquote>
              {item.comment ? <p>{item.comment}</p> : null}
              <p class="muted">
                {item.created.slice(0, 10)}
                {item.page ? ` · page ${item.page}` : ""}
                {item.orphaned ? " · orphaned" : ""}
              </p>
              <div class="toolbar">
                <button class="chip" type="button" onClick={() => makeNote(item)}>
                  Make note
                </button>
                <button class="chip" type="button" onClick={() => schedule(item)}>
                  Review
                </button>
                <a
                  class="chip"
                  download={`highlight-${item.id}.md`}
                  href={`/api/highlights/export?id=${item.id}`}
                >
                  Export
                </a>
              </div>
            </div>
          ))
        )}
        {orphaned.length > 0 ? (
          <p class="muted">
            {orphaned.length} highlight(s) lost their place after an edit; the
            quote is kept above.
          </p>
        ) : null}
      </aside>
    </div>
  );
}
