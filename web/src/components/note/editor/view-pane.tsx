import type { NoteResponse } from "../../../api/types";
import { Markdown } from "../../common/markdown";
import type { NoteController } from "../../../hooks/use-note";

export function NoteViewPane({
  current,
  controller,
}: {
  current: NoteResponse;
  controller: Pick<
    NoteController,
    "picked" | "comment" | "addHighlight" | "highlights"
  >;
}) {
  const { picked, comment, addHighlight, highlights } = controller;

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: selection capture is passive; the block has no click action.
    <div
      class="note-body"
      onMouseUp={() => {
        const selection = window.getSelection();
        const text = selection?.toString().trim() ?? "";
        if (text.length > 1) picked.value = text;
      }}
    >
      {picked.value ? (
        <div class="panel annotation-bar">
          <p class="muted">Adding a note to:</p>
          <blockquote>“{picked.value.slice(0, 240)}”</blockquote>
          <div class="toolbar">
            <input
              value={comment.value}
              placeholder="Why does this matter? (optional)"
              aria-label="Highlight comment"
              onInput={(event) => {
                comment.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button class="button" type="button" onClick={addHighlight}>
              Save highlight
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                picked.value = "";
                comment.value = "";
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}
      <Markdown text={current.text} marginNotes={highlights.value} />
    </div>
  );
}
