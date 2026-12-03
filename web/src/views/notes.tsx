import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { NoteRow, PropertyDef } from "../api/types";
import {
  loadColumns,
  loadSavedViews,
  persistColumns,
  persistSavedViews,
  type SavedNoteView,
} from "../lib/notes-views";
import { navigate, pushToast } from "../store";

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
  const selected = useSignal<string[] | null>(loadColumns());
  const views = useSignal<SavedNoteView[]>(loadSavedViews());
  const viewName = useSignal("");
  const picked = useSignal("");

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

  const allColumns = schema.value
    .filter((item) => !item.scope)
    .map((item) => item.name);
  const visible = allColumns.filter(
    (name) => selected.value === null || selected.value.includes(name),
  );

  const toggleColumn = (name: string) => {
    const current = selected.value ?? allColumns;
    const next = current.includes(name)
      ? current.filter((item) => item !== name)
      : [...current, name];
    selected.value = next;
    persistColumns(next);
  };

  const saveView = () => {
    const name = viewName.value.trim();
    if (!name) return;
    const view: SavedNoteView = {
      name,
      where: filter.value.trim(),
      sort: ordering.value,
      columns: selected.value ?? allColumns,
    };
    const next = [...views.value.filter((item) => item.name !== name), view];
    views.value = next;
    persistSavedViews(next);
    picked.value = name;
    viewName.value = "";
    pushToast(`Saved view ${name}`);
  };

  const applyView = (name: string) => {
    const view = views.value.find((item) => item.name === name);
    if (!view) return;
    filter.value = view.where;
    ordering.value = view.sort;
    selected.value = view.columns;
    persistColumns(view.columns);
    navigate({ name: "notes", where: view.where, sort: view.sort });
  };

  const removeView = () => {
    if (!picked.value) return;
    const next = views.value.filter((item) => item.name !== picked.value);
    views.value = next;
    persistSavedViews(next);
    picked.value = "";
  };

  const downloadCsv = () => {
    const header = ["path", ...visible];
    const lines = notes.value.map((note) =>
      [note.path, ...visible.map((name) => display(note.values[name]))]
        .map((cell) => `"${cell.replace(/"/g, '""')}"`)
        .join(","),
    );
    const blob = new Blob([[header.join(","), ...lines].join("\n")], {
      type: "text/csv;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "engram-notes.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  };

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

      <div class="toolbar">
        <input
          value={viewName.value}
          placeholder="save this view as…"
          aria-label="Saved view name"
          onInput={(event) => {
            viewName.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button class="button ghost" type="button" onClick={saveView}>
          Save view
        </button>
        <select
          aria-label="Saved views"
          value={picked.value}
          onChange={(event) => {
            picked.value = (event.currentTarget as HTMLSelectElement).value;
            if (picked.value) applyView(picked.value);
          }}
        >
          <option value="">Saved views…</option>
          {views.value.map((view) => (
            <option value={view.name} key={view.name}>
              {view.name}
            </option>
          ))}
        </select>
        <button
          class="button ghost"
          type="button"
          disabled={!picked.value}
          onClick={removeView}
        >
          Remove view
        </button>
        <button class="button ghost" type="button" onClick={downloadCsv}>
          Download CSV
        </button>
      </div>

      {allColumns.length > 0 ? (
        <details class="panel">
          <summary>Columns</summary>
          <div class="toolbar">
            {allColumns.map((name) => (
              <label key={name}>
                <input
                  type="checkbox"
                  checked={selected.value === null || selected.value.includes(name)}
                  onChange={() => toggleColumn(name)}
                />{" "}
                {name}
              </label>
            ))}
          </div>
        </details>
      ) : null}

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
                {visible.map((name) => (
                  <th key={name}>{name}</th>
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
                  {visible.map((name) => (
                    <td key={name}>{display(note.values[name])}</td>
                  ))}
                  <td class="muted">{note.modified.slice(0, 10)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}
