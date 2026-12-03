import type { NoteRow } from "../../api/types";
import { display, NoteLink } from "./shared";

export function NoteTable({
  notes,
  columns,
}: {
  notes: NoteRow[];
  columns: string[];
}) {
  return (
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Note</th>
            {columns.map((name) => (
              <th key={name}>{name}</th>
            ))}
            <th>Modified</th>
          </tr>
        </thead>
        <tbody>
          {notes.map((note) => (
            <tr key={note.path}>
              <td>
                <NoteLink path={note.path} />
              </td>
              {columns.map((name) => (
                <td key={name}>{display(note.values[name])}</td>
              ))}
              <td class="muted">{note.modified.slice(0, 10)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
