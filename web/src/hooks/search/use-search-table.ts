import { useSignal, type Signal } from "@preact/signals";

import { api } from "../../api/client";
import type { Hit } from "../../api/types";
import type { SearchTable, SearchTableSlice } from "./types";

export function useSearchTable(
  items: Signal<Hit[] | null>,
  error: Signal<string>,
): SearchTableSlice {
  const columns = useSignal("decision, tradeoff");
  const table = useSignal<SearchTable | null>(null);
  const extracting = useSignal(false);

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

  return { columns, table, extracting, extract, csvHref };
}
