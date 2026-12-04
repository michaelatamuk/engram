import type { NoteResponse } from "../../../api/types";
import type { NoteController } from "../../../hooks/use-note";
import { focusMode, toggleFocus } from "../../../store";
import { ShareButton } from "./share-button";

export function NoteToolbar({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: Pick<
    NoteController,
    | "mode"
    | "newName"
    | "confirming"
    | "remove"
    | "download"
    | "rename"
    | "save"
    | "draft"
  >;
}) {
  const { mode, newName, confirming, remove, download, draft } = controller;

  return (
    <div class="note-actions">
      {mode.value === "view" ? (
        <>
          <button
            class="button"
            type="button"
            onClick={() => {
              mode.value = "edit";
            }}
          >
            Edit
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
          <details class="menu">
            <summary class="button ghost" aria-label="More actions">
              ⋯
            </summary>
            <div class="menu-panel">
              <button
                type="button"
                onClick={() => {
                  newName.value = path;
                  mode.value = "rename";
                }}
              >
                Rename…
              </button>
              <button type="button" onClick={() => void download("md")}>
                Export Markdown
              </button>
              <button type="button" onClick={() => void download("html")}>
                Export HTML
              </button>
              <ShareButton path={path} />
              <button class="danger" type="button" onClick={remove}>
                {confirming.value ? "Confirm delete" : "Delete note"}
              </button>
            </div>
          </details>
        </>
      ) : mode.value === "edit" ? (
        <>
          <button class="button" type="button" onClick={controller.save}>
            Save
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              draft.value = current.raw;
              mode.value = "view";
            }}
          >
            Cancel
          </button>
        </>
      ) : null}
    </div>
  );
}
