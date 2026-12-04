import type { NoteController } from "../../../hooks/use-note";
import { focusMode, toggleFocus } from "../../../store";
import { ShareButton } from "./share-button";

export function NoteToolbar({
  path,
  controller,
}: {
  path: string;
  controller: Pick<
    NoteController,
    "mode" | "newName" | "confirming" | "remove" | "download" | "rename"
  >;
}) {
  const { mode, newName, confirming, remove, download, rename } = controller;

  return (
    <>
      <div class="toolbar">
        {mode.value === "view" ? (
          <>
            <button
              class="button ghost"
              type="button"
              onClick={() => (mode.value = "edit")}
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
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                newName.value = path;
                mode.value = "rename";
              }}
            >
              Rename
            </button>
            <button class="button ghost" type="button" onClick={remove}>
              {confirming.value ? "Confirm delete" : "Delete"}
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => void download("md")}
            >
              Export .md
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => void download("html")}
            >
              Export .html
            </button>
            <ShareButton path={path} />
          </>
        ) : null}
      </div>

      {mode.value === "rename" ? (
        <div class="toolbar">
          <input
            value={newName.value}
            aria-label="New path"
            onInput={(event) => {
              newName.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
          <button class="button" type="button" onClick={rename}>
            Rename
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => (mode.value = "view")}
          >
            Cancel
          </button>
        </div>
      ) : null}
    </>
  );
}
