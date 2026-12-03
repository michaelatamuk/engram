import type { NoteRow } from "../../api/types";
import { dateCell, groupByMonth } from "../../lib/notes-views";
import { NoteLink } from "./shared";

export function NoteCalendar({
  notes,
  property,
}: {
  notes: NoteRow[];
  property: string;
}) {
  if (!property) {
    return <p class="muted">Choose a date property for the calendar.</p>;
  }
  const groups = groupByMonth(notes, property);
  return (
    <>
      {groups.map((group) => (
        <section class="section" key={group.name}>
          <h2>
            {group.name} <span class="muted">{group.notes.length}</span>
          </h2>
          <ul>
            {group.notes.map((note) => (
              <li key={note.path}>
                <NoteLink path={note.path} />{" "}
                <span class="muted">{dateCell(note, property)}</span>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}
