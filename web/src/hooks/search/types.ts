import type { Signal } from "@preact/signals";

import type { Hit } from "../../api/types";

export type SearchTable = {
  columns: string[];
  rows: { path: string; values: Record<string, string> }[];
};

export type SearchQuery = {
  text: Signal<string>;
  items: Signal<Hit[] | null>;
  loading: Signal<boolean>;
  error: Signal<string>;
  askCount: Signal<number>;
  uniquePaths: string[];
  setText: (value: string) => void;
  submit: () => void;
  removeFilter: (token: string) => void;
  refresh: () => void;
  pick: (hit: Hit) => void;
};

export type SearchBulkState = {
  selecting: Signal<boolean>;
  chosen: Signal<string[]>;
  bulkAction: Signal<"tag" | "move" | "delete">;
  bulkValue: Signal<string>;
  undoToken: Signal<string>;
};

export type SearchBulk = SearchBulkState & {
  applyBulk: () => Promise<void>;
  undoBulk: () => Promise<void>;
};

export type SearchTableState = {
  columns: Signal<string>;
  table: Signal<SearchTable | null>;
  extracting: Signal<boolean>;
};

export type SearchTableSlice = SearchTableState & {
  extract: () => Promise<void>;
  csvHref: () => string;
};

export type SearchController = SearchQuery &
  SearchBulk &
  SearchTableSlice & {
    selected: Signal<number>;
  };
