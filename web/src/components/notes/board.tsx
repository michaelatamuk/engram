import type { NoteRow } from "../../api/types";
import { groupNotes } from "../../lib/notes-views";
import { NoteLink } from "./shared";

export function NoteBoard({
  notes,
  property,
}: {
  notes: NoteRow[];
  property: string;
}) {
  if (!property) {
    return <p class="muted">Choose a property to group the board.</p>;
  }
  const groups = groupNotes(notes, property);
  return (
    <div class="board">
      {groups.map((group) => (
        <section class="board-column" key={group.name}>
          <h3>
            {group.name} <span class="muted">{group.notes.length}</span>
          </h3>
          {group.notes.map((note) => (
            <NoteLink class="board-card" key={note.path} path={note.path} />
          ))}
        </section>
      ))}
    </div>
  );
}
