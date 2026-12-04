import type { ReaderController } from "../../hooks/use-reader";
import { focusMode, navigate, toggleFocus } from "../../store";

const STATUSES = [
  { value: "unread", label: "Unread" },
  { value: "reading", label: "Reading" },
  { value: "done", label: "Done" },
] as const;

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
      <div class="reader-meta">
        <button
          class="linkish"
          type="button"
          onClick={() => navigate({ name: "reading" })}
        >
          ← Library
        </button>
        <span class="muted">{path}</span>
      </div>
      <div class="toolbar reader-actions">
        <fieldset class="segmented">
          <legend class="visually-hidden">Reading status</legend>
          {STATUSES.map((status) => (
            <button
              key={status.value}
              type="button"
              class={savedAs.value === status.value ? "on" : ""}
              aria-pressed={savedAs.value === status.value}
              onClick={() => updateStatus(status.value)}
            >
              {status.label}
            </button>
          ))}
        </fieldset>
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
    </div>
  );
}
