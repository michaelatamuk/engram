import type { SearchController } from "../../hooks/use-search";
import { navigate } from "../../store";

export function SearchSidebar({
  controller,
}: {
  controller: SearchController;
}) {
  const {
    selecting,
    chosen,
    uniquePaths,
    undoToken,
    bulkAction,
    bulkValue,
    columns,
    table,
    extracting,
    applyBulk,
    undoBulk,
    extract,
    csvHref,
  } = controller;

  return (
    <div>
      <h2>Result tools</h2>

      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          onClick={() => {
            selecting.value = !selecting.value;
            chosen.value = [];
          }}
        >
          {selecting.value ? "Done selecting" : "Select notes"}
        </button>
        {undoToken.value ? (
          <button class="button ghost" type="button" onClick={undoBulk}>
            Undo
          </button>
        ) : null}
      </div>

      {undoToken.value ? (
        <div class="bulk">
          <p class="muted">
            {bulkAction.value === "move"
              ? `Moved to ${bulkValue.value}/`
              : bulkAction.value === "delete"
                ? "Moved to trash"
                : `Tagged ${bulkValue.value}`}
          </p>
          {bulkAction.value === "move" && bulkValue.value.trim() ? (
            <button
              class="button ghost"
              type="button"
              onClick={() =>
                navigate({ name: "search", q: `path:${bulkValue.value}` })
              }
            >
              Open {bulkValue.value}/
            </button>
          ) : null}
        </div>
      ) : null}

      {selecting.value ? (
        <div class="bulk">
          <p class="muted">{chosen.value.length} selected</p>
          <div class="toolbar">
            <button
              class="chip filter"
              type="button"
              onClick={() => {
                chosen.value = uniquePaths;
              }}
            >
              All
            </button>
            <button
              class="chip filter"
              type="button"
              onClick={() => {
                chosen.value = [];
              }}
            >
              None
            </button>
          </div>
          <select
            aria-label="Bulk action"
            value={bulkAction.value}
            onChange={(event) => {
              bulkAction.value = (event.currentTarget as HTMLSelectElement)
                .value as "tag" | "move" | "delete";
            }}
          >
            <option value="tag">Add a tag</option>
            <option value="move">Move to a folder</option>
            <option value="delete">Move to trash</option>
          </select>
          {bulkAction.value !== "delete" ? (
            <input
              value={bulkValue.value}
              placeholder={
                bulkAction.value === "tag" ? "tag name" : "folder path"
              }
              aria-label={
                bulkAction.value === "tag" ? "Tag to add" : "Destination folder"
              }
              onInput={(event) => {
                bulkValue.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
          ) : null}
          <button
            class="button"
            type="button"
            disabled={chosen.value.length === 0}
            onClick={applyBulk}
          >
            Apply
          </button>
        </div>
      ) : null}

      <h2 style="margin-top:16px">Table</h2>
      <label class="muted" for="search-columns">
        Columns, comma separated
      </label>
      <input
        id="search-columns"
        class="columns"
        value={columns.value}
        aria-label="Columns, comma separated"
        onInput={(event) => {
          columns.value = (event.currentTarget as HTMLInputElement).value;
        }}
      />
      <button
        class="button ghost"
        type="button"
        onClick={extract}
        disabled={extracting.value}
      >
        {extracting.value ? "Extracting…" : "Extract table"}
      </button>

      {table.value ? (
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Note</th>
                {table.value.columns.map((column) => (
                  <th key={column}>{column}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.value.rows.map((row) => (
                <tr key={row.path}>
                  <td class="muted">{row.path}</td>
                  {table.value?.columns.map((column) => (
                    <td key={column}>{row.values[column]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <a download="engram-table.csv" href={csvHref()}>
            Download CSV
          </a>
        </div>
      ) : null}
    </div>
  );
}
