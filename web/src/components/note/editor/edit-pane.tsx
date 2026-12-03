import { api } from "../../../api/client";
import type { NoteResponse } from "../../../api/types";
import { Markdown } from "../../common/markdown";
import type { NoteController } from "../../../hooks/use-note";

export function NoteEditPane({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: Pick<
    NoteController,
    "note" | "draft" | "mode" | "conflict" | "error" | "save"
  >;
}) {
  const { note, draft, mode, conflict, error, save } = controller;

  return (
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
  );
}
