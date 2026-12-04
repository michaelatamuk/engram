import type { NoteRow } from "../../api/types";
import { relativeDate } from "../../lib/dates";
import { display, NoteLink, noteTitle } from "./shared";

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
            <th>Title</th>
            {columns.map((name) => (
              <th key={name}>{name}</th>
            ))}
            <th>Modified</th>
          </tr>
        </thead>
        <tbody>
          {notes.map((note) => {
            const folder = note.path.split("/").slice(0, -1).join("/");
            return (
              <tr key={note.path}>
                <td class="note-cell">
                  <NoteLink
                    path={note.path}
                    class="note-title"
                    label={noteTitle(note.path)}
                  />
                  {folder ? <span class="note-folder">{folder}</span> : null}
                </td>
                {columns.map((name) => (
                  <td key={name}>{display(note.values[name])}</td>
                ))}
                <td class="note-date" title={note.modified}>
                  {relativeDate(note.modified)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
