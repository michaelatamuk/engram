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
  const { mode, vault } = controller;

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

      <NoteBanners controller={controller} status={status} />

      {mode.value === "edit" ? (
        <>
          <NoteToolbar path={path} controller={controller} />
          <NoteEditPane path={path} current={current} controller={controller} />
        </>
      ) : (
        <>
          <NoteViewPane current={current} controller={controller} />
          <NoteToolbar path={path} controller={controller} />
        </>
      )}
    </div>
  );
}
