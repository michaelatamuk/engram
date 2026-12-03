import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../../api/client";
import type { NoteController } from "../../../hooks/use-note";

type Revision = { sha: string; created: string };

export function NoteHistory({
  path,
  controller,
}: {
  path: string;
  controller: Pick<NoteController, "note" | "draft">;
}) {
  const items = useSignal<Revision[] | null>(null);
  const open = useSignal(false);
  const busy = useSignal("");
  const error = useSignal("");
  const { note, draft } = controller;

  const load = async () => {
    try {
      const data = await api.history(path);
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    items.value = null;
    open.value = false;
    busy.value = "";
    error.value = "";
  }, [path]);

  const toggle = async () => {
    if (open.value) {
      open.value = false;
      return;
    }
    open.value = true;
    await load();
  };

  const restore = async (sha: string) => {
    busy.value = sha;
    try {
      await api.restoreRevision(path, sha);
      const fresh = await api.note(path);
      note.value = fresh;
      draft.value = fresh.raw;
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <div class="panel" style="margin-top:16px">
      <h2>History</h2>
      <button class="button ghost" type="button" onClick={toggle}>
        {open.value ? "Hide history" : "Show history"}
      </button>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {open.value ? (
        items.value === null ? (
          <p class="muted">Loading…</p>
        ) : items.value.length === 0 ? (
          <p class="muted">No revisions yet.</p>
        ) : (
          <ul>
            {items.value.map((revision) => (
              <li key={revision.sha}>
                <span class="muted">
                  {revision.created.slice(0, 19).replace("T", " ")}
                </span>{" "}
                {revision.sha.slice(0, 12)}{" "}
                <button
                  class="chip"
                  type="button"
                  disabled={busy.value !== ""}
                  onClick={() => void restore(revision.sha)}
                >
                  {busy.value === revision.sha ? "Restoring…" : "Restore"}
                </button>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </div>
  );
}
