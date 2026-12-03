import { useSignal, type Signal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import type { Hit } from "../api/types";
import { isOfflineError } from "../lib/offline";
import {
  navigate,
  pushToast,
  rememberQuery,
  route,
  searchResults,
  selected,
  source,
} from "../store";

export type SearchTable = {
  columns: string[];
  rows: { path: string; values: Record<string, string> }[];
};

export type SearchController = {
  text: Signal<string>;
  items: Signal<Hit[] | null>;
  loading: Signal<boolean>;
  error: Signal<string>;
  askCount: Signal<number>;
  columns: Signal<string>;
  table: Signal<SearchTable | null>;
  extracting: Signal<boolean>;
  selecting: Signal<boolean>;
  chosen: Signal<string[]>;
  bulkAction: Signal<"tag" | "move" | "delete">;
  bulkValue: Signal<string>;
  undoToken: Signal<string>;
  selected: Signal<number>;
  uniquePaths: string[];
  setText: (value: string) => void;
  submit: () => void;
  removeFilter: (token: string) => void;
  pick: (hit: Hit) => void;
  applyBulk: () => Promise<void>;
  undoBulk: () => Promise<void>;
  extract: () => Promise<void>;
  csvHref: () => string;
};

export function useSearch(query: string): SearchController {
  const text = useSignal(query);
  const items = useSignal<Hit[] | null>(null);
  const loading = useSignal(false);
  const error = useSignal("");
  const askCount = useSignal(0);
  const debounce = useRef<number | undefined>(undefined);
  const columns = useSignal("decision, tradeoff");
  const table = useSignal<SearchTable | null>(null);
  const extracting = useSignal(false);
  const selecting = useSignal(false);
  const chosen = useSignal<string[]>([]);
  const bulkAction = useSignal<"tag" | "move" | "delete">("tag");
  const bulkValue = useSignal("");
  const undoToken = useSignal("");

  const uniquePaths = Array.from(
    new Set((items.value ?? []).map((hit) => hit.path)),
  );

  async function applyBulk() {
    const action = bulkAction.value;
    const paths = chosen.value.slice();
    if (!paths.length) return;

    try {
      const result = await api.bulk(action, paths, bulkValue.value);
      undoToken.value = result.undo;
      chosen.value = [];
      if (action !== "tag") {
        items.value = (items.value ?? []).filter(
          (hit) => !paths.includes(hit.path),
        );
      }
      pushToast(
        `${result.changed} ${result.changed === 1 ? "note" : "notes"} updated`,
      );
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  }

  async function undoBulk() {
    if (!undoToken.value) return;
    try {
      await api.undo(undoToken.value);
      undoToken.value = "";
      pushToast("Restored the previous state");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  }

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
          error.value = isOfflineError(cause)
            ? "Search needs a connection. Notes you opened before are still readable offline."
            : cause instanceof Error
              ? cause.message
              : String(cause);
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

  function setText(value: string) {
    text.value = value;
    window.clearTimeout(debounce.current);
    debounce.current = window.setTimeout(() => {
      if (!value.trim()) return;
      history.replaceState({}, "", `/search?q=${encodeURIComponent(value)}`);
      route.value = { name: "search", q: value };
    }, 120);
  }

  function submit() {
    const value = text.value.trim();
    if (value) {
      rememberQuery(value);
      navigate({ name: "search", q: value });
    }
  }

  function removeFilter(token: string) {
    const rest = query
      .split(/\s+/)
      .filter((part) => part !== token)
      .join(" ");
    navigate({ name: "search", q: rest });
  }

  function pick(hit: Hit) {
    if (!selecting.value) {
      navigate({ name: "note", path: hit.path });
      return;
    }
    chosen.value = chosen.value.includes(hit.path)
      ? chosen.value.filter((item) => item !== hit.path)
      : [...chosen.value, hit.path];
  }

  return {
    text,
    items,
    loading,
    error,
    askCount,
    columns,
    table,
    extracting,
    selecting,
    chosen,
    bulkAction,
    bulkValue,
    undoToken,
    selected,
    uniquePaths,
    setText,
    submit,
    removeFilter,
    pick,
    applyBulk,
    undoBulk,
    extract,
    csvHref,
  };
}
