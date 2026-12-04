import type { NoteResponse } from "../../api/types";
import type { NoteController } from "../../hooks/use-note";
import { NoteHighlights } from "./sidebar/highlights";
import { NoteHistory } from "./sidebar/history";
import { NoteLinks } from "./sidebar/links";
import { NoteProperties } from "./sidebar/properties";
import { NoteTags } from "./sidebar/tags";

export function NoteSidebar({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: NoteController;
}) {
  return (
    <div class="note-sidebar">
      <NoteTags path={path} current={current} controller={controller} />
      <NoteProperties controller={controller} />
      <NoteHighlights controller={controller} />
      <NoteLinks path={path} current={current} controller={controller} />
      <NoteHistory path={path} controller={controller} />
    </div>
  );
}
