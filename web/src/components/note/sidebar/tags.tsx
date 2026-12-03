import { api } from "../../../api/client";
import type { NoteResponse } from "../../../api/types";
import type { NoteController } from "../../../hooks/use-note";

export function NoteTags({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: Pick<NoteController, "note" | "draft" | "tagInput">;
}) {
  const { note, draft, tagInput } = controller;

  return (
    <div class="panel">
      <h2>Tags</h2>
      <div class="chips">
        {current.tags.length === 0 ? (
          <span class="muted">No tags yet.</span>
        ) : (
          current.tags.map((tag) => (
            <button
              class="chip filter"
              type="button"
              key={tag}
              title="Remove this tag"
              onClick={async () => {
                await api.setTags(
                  path,
                  current.tags.filter((item) => item !== tag),
                );
                const fresh = await api.note(path);
                note.value = fresh;
                draft.value = fresh.raw;
              }}
            >
              {tag} ×
            </button>
          ))
        )}
      </div>
      <div class="toolbar" style="margin-top:8px">
        <input
          value={tagInput.value}
          placeholder="add a tag"
          aria-label="Add a tag"
          onInput={(event) => {
            tagInput.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="button ghost"
          type="button"
          onClick={async () => {
            const tag = tagInput.value.trim();
            if (!tag) return;
            await api.setTags(path, [...current.tags, tag]);
            tagInput.value = "";
            const fresh = await api.note(path);
            note.value = fresh;
            draft.value = fresh.raw;
          }}
        >
          Add
        </button>
      </div>
    </div>
  );
}
