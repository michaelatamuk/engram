import { selected } from "../store";
import { useSearchBulk, useSearchBulkState } from "./search/use-search-bulk";
import { useSearchQuery } from "./search/use-search-query";
import { useSearchTable } from "./search/use-search-table";
import type { SearchController } from "./search/types";

export type { SearchController, SearchTable } from "./search/types";

export function useSearch(query: string): SearchController {
  const bulkState = useSearchBulkState();
  const queryState = useSearchQuery(query, bulkState);
  const bulk = useSearchBulk(bulkState, queryState.refresh);
  const table = useSearchTable(queryState.items, queryState.error);

  return {
    text: queryState.text,
    items: queryState.items,
    loading: queryState.loading,
    error: queryState.error,
    askCount: queryState.askCount,
    columns: table.columns,
    table: table.table,
    extracting: table.extracting,
    selecting: bulk.selecting,
    chosen: bulk.chosen,
    bulkAction: bulk.bulkAction,
    bulkValue: bulk.bulkValue,
    undoToken: bulk.undoToken,
    selected,
    uniquePaths: queryState.uniquePaths,
    setText: queryState.setText,
    submit: queryState.submit,
    removeFilter: queryState.removeFilter,
    refresh: queryState.refresh,
    pick: queryState.pick,
    applyBulk: bulk.applyBulk,
    undoBulk: bulk.undoBulk,
    extract: table.extract,
    csvHref: table.csvHref,
  };
}
