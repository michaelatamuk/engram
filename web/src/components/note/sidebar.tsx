import type { NoteResponse } from "../../api/types";
import type { NoteController } from "../../hooks/use-note";
import { NoteHighlights } from "./sidebar/highlights";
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
    <aside>
      <NoteTags path={path} current={current} controller={controller} />
      <NoteProperties controller={controller} />
      <NoteHighlights controller={controller} />
      <NoteLinks path={path} current={current} controller={controller} />
    </aside>
  );
}
