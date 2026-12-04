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
import { NotesToolbar } from "../components/notes/toolbar";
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
        <NotesToolbar
          active={active}
          filterProperties={filterProperties}
          propName={propName}
          propValue={propValue}
          values={values}
          ordering={ordering}
          mode={mode}
          groupProperty={groupProperty}
          dateProperty={dateProperty}
          allColumns={allColumns}
          selected={selected}
          views={views}
          viewName={viewName}
          picked={picked}
          onClear={() => applyFilters([])}
          onRemoveFilter={removeFilter}
          onAddFilter={addFilter}
          onSort={(nextSort) => {
            ordering.value = nextSort;
            navigate({
              name: "notes",
              where: filter.value,
              sort: nextSort,
            });
          }}
          onGroup={(value) => {
            groupBy.value = value;
          }}
          onDate={(value) => {
            dateBy.value = value;
          }}
          onToggleColumn={toggleColumn}
          onSaveView={saveView}
          onApplyView={applyView}
          onRemoveView={removeView}
          onDownloadCsv={downloadCsv}
        />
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
