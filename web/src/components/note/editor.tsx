import { api } from "../../api/client";
import type { NoteResponse } from "../../api/types";
import { Markdown } from "../common/markdown";
import { type NoteController, readingMinutes } from "../../hooks/use-note";
import type { SyncState } from "../../lib/offline";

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
  const {
    note,
    draft,
    mode,
    conflict,
    error,
    newName,
    confirming,
    vault,
    picked,
    comment,
    offlineCopy,
    queued,
    save,
    resolveQueued,
    remove,
    download,
    rename,
    addHighlight,
  } = controller;

  return (
    <div>
      <p class="muted">
        {path} · {readingMinutes(current.text)} min ·{" "}
        {current.modified.slice(0, 16).replace("T", " ")}
        {vault.value?.obsidian ? (
          <>
            {" · "}
            <a
              href={`obsidian://open?vault=${encodeURIComponent(
                vault.value.vault_name,
              )}&file=${encodeURIComponent(path.replace(/\.md$/, ""))}`}
            >
              Open in Obsidian
            </a>
          </>
        ) : null}
      </p>

      <div class="badges">
        {!offlineCopy.value ? (
          <span class={status === "synced" ? "chip sync" : "chip sync pending"}>
            {status === "synced" ? "synced" : status}
          </span>
        ) : null}
        {offlineCopy.value ? <span class="chip">offline copy</span> : null}
      </div>

      {queued.value && (status === "conflict" || status === "failed") ? (
        <div class="panel warning sync-panel" role="alert">
          <h2>
            {status === "conflict"
              ? "This note changed elsewhere"
              : "This change did not reach the server"}
          </h2>
          <p class="muted">
            Your offline version starts: “{queued.value.content.slice(0, 120)}”
          </p>
          {queued.value.error ? (
            <p class="muted">{queued.value.error}</p>
          ) : null}
          <div class="toolbar">
            <button
              class="button"
              type="button"
              onClick={() => resolveQueued("mine")}
            >
              Keep mine
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => resolveQueued("theirs")}
            >
              Keep theirs
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => resolveQueued("both")}
            >
              Keep both
            </button>
          </div>
        </div>
      ) : null}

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

      {mode.value === "edit" ? (
        <>
          {conflict.value ? (
            <div class="panel warning">
              <h2>This note changed while you were editing</h2>
              <p class="muted">{error.value}</p>
              <div class="toolbar">
                <button
                  class="button ghost"
                  type="button"
                  onClick={async () => {
                    const fresh = await api.note(path);
                    note.value = fresh;
                    draft.value = fresh.raw;
                    conflict.value = false;
                  }}
                >
                  Load their version
                </button>
                <button
                  class="button"
                  type="button"
                  onClick={async () => {
                    const fresh = await api.note(path);
                    note.value = fresh;
                    await save();
                  }}
                >
                  Keep mine
                </button>
              </div>
            </div>
          ) : null}

          <div class="split">
            <textarea
              class="editor"
              value={draft.value}
              aria-label="Note source"
              onInput={(event) => {
                draft.value = (event.currentTarget as HTMLTextAreaElement).value;
              }}
            />
            <div class="preview">
              <Markdown text={draft.value} />
            </div>
          </div>

          <div class="toolbar">
            <button class="button" type="button" onClick={save}>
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
          </div>
        </>
      ) : (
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
          <Markdown text={current.text} />
        </div>
      )}
    </div>
  );
}
