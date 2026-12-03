import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import type { Hit } from "../api/types";
import { AnswerPanel } from "../components/answer";
import { Highlight } from "../components/highlight";
import { SourcePanel } from "../components/source";
import { navigate, rememberQuery, route, searchResults, selected, source } from "../store";

export function SearchView({ query }: { query: string }) {
  const text = useSignal(query);
  const items = useSignal<Hit[] | null>(null);
  const loading = useSignal(false);
  const error = useSignal("");
  const askCount = useSignal(0);
  const debounce = useRef<number | undefined>(undefined);
  const columns = useSignal("decision, tradeoff");
  const table = useSignal<{
    columns: string[];
    rows: { path: string; values: Record<string, string> }[];
  } | null>(null);
  const extracting = useSignal(false);

  useEffect(() => {
    text.value = query;
  }, [query]);

  useEffect(() => {
    if (!query.trim()) {
      return;
    }

    let cancelled = false;
    const controller = new AbortController();
    loading.value = true;
    error.value = "";
    source.value = null;

    api
      .search(query, controller.signal)
      .then((data) => {
        if (cancelled) return;
        items.value = data.items;
        searchResults.value = data.items;
        selected.value = 0;
        if (data.error) error.value = data.error;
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
      controller.abort();
    };
  }, [query]);

  useEffect(() => {
    document.querySelector(".hit.selected")?.scrollIntoView({ block: "nearest" });
  }, [selected.value]);

  const filters = query
    .split(/\s+/)
    .filter((token) => /^(path|tag|after|before):/.test(token));

  async function extract() {
    const paths = (items.value ?? []).slice(0, 5).map((hit) => hit.path);
    const names = columns.value
      .split(",")
      .map((value) => value.trim())
      .filter(Boolean);
    if (!paths.length || !names.length) return;

    extracting.value = true;
    try {
      const data = await api.extract(paths, names);
      table.value = { columns: data.columns, rows: data.rows };
      if (data.error) error.value = data.error;
    } finally {
      extracting.value = false;
    }
  }

  function csvHref(): string {
    const current = table.value;
    if (!current) return "#";
    const header = ["path", ...current.columns].join(",");
    const lines = current.rows.map((row) =>
      [row.path, ...current.columns.map((column) => row.values[column] ?? "")]
        .map((cell) => `"${cell.replace(/"/g, '""')}"`)
        .join(","),
    );
    return `data:text/csv;charset=utf-8,${encodeURIComponent([header, ...lines].join("\n"))}`;
  }

  return (
    <>
      <div>
        <form
          class="searchbar"
          onSubmit={(event) => {
            event.preventDefault();
            const value = text.value.trim();
            if (value) {
              rememberQuery(value);
              navigate({ name: "search", q: value });
            }
          }}
        >
          <input
            value={text.value}
            aria-label="Search your vault"
            placeholder="Search your vault…"
            onInput={(event) => {
              const value = (event.currentTarget as HTMLInputElement).value;
              text.value = value;
              window.clearTimeout(debounce.current);
              debounce.current = window.setTimeout(() => {
                if (!value.trim()) return;
                history.replaceState({}, "", `/search?q=${encodeURIComponent(value)}`);
                route.value = { name: "search", q: value };
              }, 200);
            }}
          />
          <button class="button" type="submit">
            Search
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              if (query.trim()) askCount.value += 1;
            }}
          >
            Ask
          </button>
        </form>

        <AnswerPanel question={query} request={askCount.value} />

        {filters.length > 0 ? (
          <div class="chips">
            {filters.map((token) => (
              <button
                class="chip filter"
                type="button"
                key={token}
                title="Remove this filter"
                onClick={() => {
                  const rest = query
                    .split(/\s+/)
                    .filter((part) => part !== token)
                    .join(" ");
                  navigate({ name: "search", q: rest });
                }}
              >
                {token} ×
              </button>
            ))}
          </div>
        ) : null}

        <p class="visually-hidden" aria-live="polite">
          {loading.value ? "Searching" : `${items.value?.length ?? 0} passages`}
        </p>

        {loading.value ? (
          <>
            <div class="skeleton" />
            <div class="skeleton" />
          </>
        ) : null}

        {error.value ? (
          <div class="panel">
            <h2>Search failed</h2>
            <p class="muted">{error.value}</p>
          </div>
        ) : null}

        {!loading.value && items.value?.length === 0 ? (
          <div class="empty">Nothing found.</div>
        ) : null}

        {items.value?.map((hit, position) => (
          <button
            class={position === selected.value ? "hit selected" : "hit"}
            type="button"
            key={`${hit.path}-${hit.heading}`}
            onClick={() => navigate({ name: "note", path: hit.path })}
          >
            <div class="top-row">
              <span>{hit.path}</span>
              <span>{hit.cosine > 0 ? hit.cosine.toFixed(3) : "bm25"}</span>
            </div>
            <h3>{hit.heading || "—"}</h3>
            <p>
              <Highlight text={hit.snippet} query={query} />
            </p>
          </button>
        ))}
      </div>

      <SourcePanel />

      <aside class="panel">
        <h2>Results</h2>
        <p class="muted">{items.value?.length ?? 0} passages</p>

        <h2 style="margin-top:16px">Table</h2>
        <input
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
      </aside>
    </>
  );
}
