import type { Signal } from "@preact/signals";

import type { NoteViewMode, SavedNoteView } from "../../lib/notes-views";

export type NotesFilter = { name: string; value: string };

export function NotesToolbar({
  active,
  filterProperties,
  propName,
  propValue,
  values,
  ordering,
  mode,
  groupProperty,
  dateProperty,
  allColumns,
  selected,
  views,
  viewName,
  picked,
  onClear,
  onRemoveFilter,
  onAddFilter,
  onSort,
  onGroup,
  onDate,
  onToggleColumn,
  onSaveView,
  onApplyView,
  onRemoveView,
  onDownloadCsv,
}: {
  active: NotesFilter[];
  filterProperties: string[];
  propName: Signal<string>;
  propValue: Signal<string>;
  values: string[];
  ordering: Signal<string>;
  mode: Signal<NoteViewMode>;
  groupProperty: string;
  dateProperty: string;
  allColumns: string[];
  selected: Signal<string[] | null>;
  views: Signal<SavedNoteView[]>;
  viewName: Signal<string>;
  picked: Signal<string>;
  onClear: () => void;
  onRemoveFilter: (name: string) => void;
  onAddFilter: (value: string) => void;
  onSort: (value: string) => void;
  onGroup: (value: string) => void;
  onDate: (value: string) => void;
  onToggleColumn: (name: string) => void;
  onSaveView: () => void;
  onApplyView: (name: string) => void;
  onRemoveView: () => void;
  onDownloadCsv: () => void;
}) {
  return (
    <>
      {active.map((item) => (
        <button
          class="chip filter"
          type="button"
          key={item.name}
          title="Remove this filter"
          onClick={() => onRemoveFilter(item.name)}
        >
          {item.name} = {item.value} ×
        </button>
      ))}
      {active.length > 0 ? (
        <button class="button ghost" type="button" onClick={onClear}>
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
            propName.value = (event.currentTarget as HTMLSelectElement).value;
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
              onAddFilter(propValue.value);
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
            onSort((event.currentTarget as HTMLSelectElement).value);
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
              onGroup((event.currentTarget as HTMLSelectElement).value);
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
              onDate((event.currentTarget as HTMLSelectElement).value);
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
                    selected.value === null || selected.value.includes(name)
                  }
                  onChange={() => onToggleColumn(name)}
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
                viewName.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button class="button" type="button" onClick={onSaveView}>
              Save
            </button>
          </div>
          {views.value.map((view) => (
            <button
              type="button"
              key={view.name}
              onClick={() => onApplyView(view.name)}
            >
              {view.name}
            </button>
          ))}
          {picked.value ? (
            <button class="danger" type="button" onClick={onRemoveView}>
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
          <button type="button" onClick={onDownloadCsv}>
            Download CSV
          </button>
        </div>
      </details>
    </>
  );
}
