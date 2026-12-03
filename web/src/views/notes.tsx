import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { NoteRow, PropertyDef } from "../api/types";
import { navigate } from "../store";

function display(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}

export function NotesView({ where, sort }: { where: string; sort: string }) {
  const notes = useSignal<NoteRow[]>([]);
  const schema = useSignal<PropertyDef[]>([]);
  const filter = useSignal(where);
  const ordering = useSignal(sort);
  const loading = useSignal(false);
  const error = useSignal("");

  useEffect(() => {
    filter.value = where;
    ordering.value = sort;
  }, [where, sort]);

  useEffect(() => {
    let cancelled = false;
    loading.value = true;
    api
      .notesList(where, sort)
      .then((data) => {
        if (cancelled) return;
        notes.value = data.notes;
        schema.value = data.schema;
        error.value = "";
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      })
      .finally(() => {
        if (!cancelled) loading.value = false;
      });
    return () => {
      cancelled = true;
    };
  }, [where, sort]);

  const columns = schema.value.filter((item) => !item.scope);

  return (
    <div>
      <h1>Notes</h1>
      <form
        class="toolbar"
        onSubmit={(event) => {
          event.preventDefault();
          navigate({
            name: "notes",
            where: filter.value.trim(),
            sort: ordering.value,
          });
        }}
      >
        <input
          value={filter.value}
          placeholder="filter: status=active priority=high"
          aria-label="Filter notes by property"
          onInput={(event) => {
            filter.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <select
          aria-label="Sort notes"
          value={ordering.value}
          onChange={(event) => {
            ordering.value = (event.currentTarget as HTMLSelectElement).value;
          }}
        >
          <option value="path">Path</option>
          <option value="-path">Path, reversed</option>
          <option value="-modified">Newest change</option>
          <option value="-created">Newest first</option>
        </select>
        <button class="button" type="submit">
          Apply
        </button>
      </form>

      {error.value ? <p class="muted">{error.value}</p> : null}
      {!loading.value && notes.value.length === 0 && !error.value ? (
        <div class="empty">No notes match.</div>
      ) : null}

      {notes.value.length > 0 ? (
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Note</th>
                {columns.map((column) => (
                  <th key={column.name}>{column.name}</th>
                ))}
                <th>Modified</th>
              </tr>
            </thead>
            <tbody>
              {notes.value.map((note) => (
                <tr key={note.path}>
                  <td>
                    <a
                      href={`/note?path=${encodeURIComponent(note.path)}`}
                      onClick={(event) => {
                        event.preventDefault();
                        navigate({ name: "note", path: note.path });
                      }}
                    >
                      {note.path}
                    </a>
                  </td>
                  {columns.map((column) => (
                    <td key={column.name}>{display(note.values[column.name])}</td>
                  ))}
                  <td class="muted">
                    {note.modified.slice(0, 10)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
