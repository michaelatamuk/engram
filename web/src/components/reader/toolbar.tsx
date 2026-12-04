import type { ReaderController } from "../../hooks/use-reader";
import { focusMode, navigate, toggleFocus } from "../../store";

export function ReaderToolbar({
  path,
  controller,
}: {
  path: string;
  controller: ReaderController;
}) {
  const { savedAs, updateStatus } = controller;

  return (
    <div class="reader-head">
      <p class="muted">{path}</p>
      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          onClick={() => updateStatus("unread")}
        >
          Unread
        </button>
        <button
          class="button ghost"
          type="button"
          onClick={() => updateStatus("reading")}
        >
          Reading
        </button>
        <button
          class="button ghost"
          type="button"
          onClick={() => updateStatus("done")}
        >
          Done
        </button>
        <button
          class="button ghost"
          type="button"
          aria-pressed={focusMode.value}
          title="Hide chrome; Esc exits"
          onClick={toggleFocus}
        >
          Focus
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
  );
}
