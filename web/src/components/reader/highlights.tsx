import type { ReaderController } from "../../hooks/use-reader";

export function ReaderHighlights({
  controller,
}: {
  controller: ReaderController;
}) {
  const { highlights, makeNote, schedule } = controller;
  const orphaned = highlights.value.filter((item) => item.orphaned);

  return (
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
  );
}
