import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { NoteRow, PropertyDef } from "../api/types";
import { BrowseTabs } from "../components/app/browse-tabs";
import { Page } from "../components/app/page";
import { NoteBoard } from "../components/notes/board";
import { NoteCalendar } from "../components/notes/calendar";
import { display } from "../components/notes/shared";
import { NoteTable } from "../components/notes/table";
import {
  loadColumns,
  loadSavedViews,
  persistColumns,
  persistSavedViews,
  type NoteViewMode,
  type SavedNoteView,
} from "../lib/notes-views";
import { captureOpen, navigate, pushToast } from "../store";

function parseFilters(where: string) {
  const filters: { name: string; value: string }[] = [];
  for (const token of where.split(/\s+/)) {
    const [name, value] = token.split("=");
    if (name && value) filters.push({ name, value });
  }
  return filters;
}

function serialiseFilters(filters: { name: string; value: string }[]) {
  return filters.map((item) => `${item.name}=${item.value}`).join(" ");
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
  const mode = useSignal<NoteViewMode>("table");
  const groupBy = useSignal("");
  const dateBy = useSignal("");
  const propName = useSignal("");
  const propValue = useSignal("");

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
  const filterProperties = [
    ...new Set([
      ...allColumns,
      ...notes.value.flatMap((note) => Object.keys(note.values)),
    ]),
  ].sort();
  const visible = allColumns.filter(
    (name) => selected.value === null || selected.value.includes(name),
  );
  const groupProperty = groupBy.value || allColumns[0] || "";
  const dateProperty = dateBy.value || allColumns[0] || "";

  const active = parseFilters(filter.value);
  const def = schema.value.find((item) => item.name === propName.value);
  const observed = new Set<string>();
  for (const note of notes.value) {
    const value = note.values[propName.value];
    for (const item of Array.isArray(value) ? value : [value]) {
      if (item !== undefined && item !== null && item !== "") {
        observed.add(String(item));
      }
    }
  }
  const values = [...new Set([...(def?.options ?? []), ...observed])].sort();

  const applyFilters = (next: { name: string; value: string }[]) => {
    const nextWhere = serialiseFilters(next);
    filter.value = nextWhere;
    navigate({ name: "notes", where: nextWhere, sort: ordering.value });
  };

  const addFilter = (value: string) => {
    if (!propName.value || !value.trim()) return;
    const next = [
      ...active.filter((item) => item.name !== propName.value),
      { name: propName.value, value: value.trim() },
    ];
    applyFilters(next);
    propName.value = "";
    propValue.value = "";
  };

  const removeFilter = (name: string) => {
    applyFilters(active.filter((item) => item.name !== name));
  };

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
      mode: mode.value,
      group: groupBy.value,
      date: dateBy.value,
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
    mode.value = view.mode ?? "table";
    groupBy.value = view.group ?? "";
    dateBy.value = view.date ?? "";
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
    <Page
      title="Notes"
      tabs={<BrowseTabs />}
      description={
        loading.value
          ? "Loading…"
          : `${notes.value.length} note${notes.value.length === 1 ? "" : "s"}`
      }
      actions={
        <button
          class="button"
          type="button"
          onClick={() => {
            captureOpen.value = true;
          }}
        >
          New note
        </button>
      }
      tools={
        <>
          {active.map((item) => (
            <button
              class="chip filter"
              type="button"
              key={item.name}
              title="Remove this filter"
              onClick={() => removeFilter(item.name)}
            >
              {item.name} = {item.value} ×
            </button>
          ))}
          {active.length > 0 ? (
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                applyFilters([]);
              }}
            >
              Clear
            </button>
          ) : null}
          <label class="control">
            Filter
            <select
              aria-label="Filter property"
              value={propName.value}
              disabled={filterProperties.length === 0}
              onChange={(event) => {
                propName.value = (event.currentTarget as HTMLSelectElement)
                  .value;
                propValue.value = "";
              }}
            >
              <option value="">
                {filterProperties.length === 0 ? "No properties" : "Property…"}
              </option>
              {filterProperties.map((name) => (
                <option value={name} key={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          {propName.value ? (
            <label class="control">
              is
              <select
                aria-label="Filter value"
                value={propValue.value}
                disabled={values.length === 0}
                onChange={(event) => {
                  propValue.value = (event.currentTarget as HTMLSelectElement)
                    .value;
                  addFilter(propValue.value);
                }}
              >
                <option value="">
                  {values.length === 0 ? "No values" : "Any value"}
                </option>
                {values.map((value) => (
                  <option value={value} key={value}>
                    {value}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          <label class="control">
            Sort
            <select
              aria-label="Sort notes"
              value={ordering.value}
              onChange={(event) => {
                const nextSort = (event.currentTarget as HTMLSelectElement)
                  .value;
                ordering.value = nextSort;
                navigate({
                  name: "notes",
                  where: filter.value,
                  sort: nextSort,
                });
              }}
            >
              <option value="path">Path A–Z</option>
              <option value="-path">Path Z–A</option>
              <option value="-modified">Recently changed</option>
              <option value="-created">Recently created</option>
            </select>
          </label>
          <label class="control">
            View
            <select
              aria-label="Notes layout"
              value={mode.value}
              onChange={(event) => {
                mode.value = (event.currentTarget as HTMLSelectElement)
                  .value as NoteViewMode;
              }}
            >
              <option value="table">Table</option>
              <option value="board">Board</option>
              <option value="calendar">Calendar</option>
            </select>
          </label>
          {mode.value === "board" ? (
            <label class="control">
              Group
              <select
                aria-label="Board property"
                value={groupProperty}
                onChange={(event) => {
                  groupBy.value = (event.currentTarget as HTMLSelectElement)
                    .value;
                }}
              >
                {allColumns.map((name) => (
                  <option value={name} key={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {mode.value === "calendar" ? (
            <label class="control">
              Date
              <select
                aria-label="Calendar property"
                value={dateProperty}
                onChange={(event) => {
                  dateBy.value = (event.currentTarget as HTMLSelectElement)
                    .value;
                }}
              >
                {allColumns.map((name) => (
                  <option value={name} key={name}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
          ) : null}
          {allColumns.length > 0 ? (
            <details class="menu">
              <summary class="button ghost">Columns</summary>
              <div class="menu-panel">
                {allColumns.map((name) => (
                  <label class="menu-check" key={name}>
                    <input
                      type="checkbox"
                      checked={
                        selected.value === null ||
                        selected.value.includes(name)
                      }
                      onChange={() => toggleColumn(name)}
                    />
                    {name}
                  </label>
                ))}
              </div>
            </details>
          ) : null}
          <details class="menu">
            <summary class="button ghost">Saved views</summary>
            <div class="menu-panel">
              <div class="menu-row">
                <input
                  value={viewName.value}
                  placeholder="Save this view as…"
                  aria-label="Saved view name"
                  onInput={(event) => {
                    viewName.value = (
                      event.currentTarget as HTMLInputElement
                    ).value;
                  }}
                />
                <button class="button" type="button" onClick={saveView}>
                  Save
                </button>
              </div>
              {views.value.map((view) => (
                <button
                  type="button"
                  key={view.name}
                  onClick={() => applyView(view.name)}
                >
                  {view.name}
                </button>
              ))}
              {picked.value ? (
                <button
                  class="danger"
                  type="button"
                  onClick={() => {
                    removeView();
                  }}
                >
                  Remove {picked.value}
                </button>
              ) : null}
            </div>
          </details>
          <details class="menu">
            <summary class="button ghost" aria-label="More note actions">
              More
            </summary>
            <div class="menu-panel">
              <button type="button" onClick={downloadCsv}>
                Download CSV
              </button>
            </div>
          </details>
        </>
      }
    >
      {error.value ? <p class="muted">{error.value}</p> : null}
      {!loading.value && notes.value.length === 0 && !error.value ? (
        <div class="empty">
          <p>No notes match.</p>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              filter.value = "";
              propName.value = "";
              propValue.value = "";
              navigate({ name: "notes", where: "", sort: ordering.value });
            }}
          >
            Clear filters
          </button>
        </div>
      ) : null}

      {notes.value.length > 0 ? (
        mode.value === "table" ? (
          <NoteTable notes={notes.value} columns={visible} />
        ) : mode.value === "board" ? (
          <NoteBoard notes={notes.value} property={groupProperty} />
        ) : (
          <NoteCalendar notes={notes.value} property={dateProperty} />
        )
      ) : null}
    </Page>
  );
}
