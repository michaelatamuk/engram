import type { NoteController } from "../../../hooks/use-note";
import type { SyncState } from "../../../lib/offline";

export function NoteBanners({
  controller,
  status,
}: {
  controller: Pick<NoteController, "offlineCopy" | "queued" | "resolveQueued">;
  status: SyncState;
}) {
  const { offlineCopy, queued, resolveQueued } = controller;

  return (
    <>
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
    </>
  );
}
