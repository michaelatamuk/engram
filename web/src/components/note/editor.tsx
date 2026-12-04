import type { NoteResponse } from "../../api/types";
import { type NoteController, readingMinutes } from "../../hooks/use-note";
import type { SyncState } from "../../lib/offline";
import { NoteBanners } from "./editor/banners";
import { NoteEditPane } from "./editor/edit-pane";
import { NoteToolbar } from "./editor/toolbar";
import { NoteViewPane } from "./editor/view-pane";

export function NoteEditor({
  path,
  current,
  controller,
  status,
}: {
  path: string;
  current: NoteResponse;
  controller: NoteController;
  status: SyncState;
}) {
  const { mode, vault, draft, newName, rename } = controller;
  const source = mode.value === "edit" ? draft.value : current.text;
  const heading = source.match(/^\s*#\s+(.+?)\s*\r?\n+/);
  const title =
    heading?.[1]?.trim() ||
    current.title ||
    path.split("/").pop()?.replace(/\.md$/, "") ||
    "Note";
  const body =
    mode.value === "view" && heading
      ? { ...current, text: current.text.slice(heading[0].length) }
      : current;

  return (
    <div class="note-editor">
      <header class="note-head">
        <div class="note-title">
          <h1>{title}</h1>
          <p class="note-meta">
            <span class="path">{path}</span>
            <span>{readingMinutes(current.text)} min</span>
            <span>{current.modified.slice(0, 16).replace("T", " ")}</span>
            {vault.value?.obsidian ? (
              <a
                href={`obsidian://open?vault=${encodeURIComponent(
                  vault.value.vault_name,
                )}&file=${encodeURIComponent(path.replace(/\.md$/, ""))}`}
              >
                Open in Obsidian
              </a>
            ) : null}
          </p>
        </div>
        <NoteToolbar
          path={path}
          current={current}
          controller={controller}
        />
      </header>

      {mode.value === "rename" ? (
        <div class="toolbar note-rename">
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

      <NoteBanners controller={controller} status={status} />

      {mode.value === "edit" ? (
        <NoteEditPane path={path} controller={controller} />
      ) : (
        <NoteViewPane current={body} controller={controller} />
      )}
    </div>
  );
}
