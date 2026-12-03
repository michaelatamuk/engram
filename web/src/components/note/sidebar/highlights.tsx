import type { NoteController } from "../../../hooks/use-note";

export function NoteHighlights({
  controller,
}: {
  controller: Pick<NoteController, "highlights" | "dropHighlight">;
}) {
  const { highlights, dropHighlight } = controller;

  return (
    <div class="panel" style="margin-top:16px">
      <h2>Highlights</h2>
      {highlights.value.length === 0 ? (
        <p class="muted">Select a passage to highlight it.</p>
      ) : (
        <ul class="annotations">
          {highlights.value.map((item) => (
            <li key={item.id}>
              <blockquote>“{item.quote}”</blockquote>
              {item.comment ? <p>{item.comment}</p> : null}
              <button
                class="chip"
                type="button"
                title="Delete this highlight"
                onClick={() => dropHighlight(item.id)}
              >
                remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
