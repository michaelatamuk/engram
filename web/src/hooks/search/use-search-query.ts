import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { Hit } from "../../api/types";
import { isOfflineError } from "../../lib/offline";
import { groupHits } from "../../lib/search-groups";
import {
  navigate,
  rememberQuery,
  route,
  searchResults,
  selected,
  source,
} from "../../store";
import type { SearchBulkState, SearchQuery } from "./types";

export function useSearchQuery(
  query: string,
  bulk: SearchBulkState,
): SearchQuery {
  const text = useSignal(query);
  const items = useSignal<Hit[] | null>(null);
  const loading = useSignal(false);
  const error = useSignal("");
  const askCount = useSignal(0);
  const refreshTick = useSignal(0);
  const debounce = useRef<number | undefined>(undefined);

  const uniquePaths = Array.from(
    new Set((items.value ?? []).map((hit) => hit.path)),
  );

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
        searchResults.value = groupHits(data.items).map((group) => group.lead);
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
  }, [query, refreshTick.value]);

  useEffect(() => {
    document.querySelector(".hit.selected")?.scrollIntoView({ block: "nearest" });
  }, [selected.value]);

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

  function refresh() {
    refreshTick.value += 1;
  }

  function pick(hit: Hit) {
    if (!bulk.selecting.value) {
      navigate({ name: "note", path: hit.path });
      return;
    }
    bulk.chosen.value = bulk.chosen.value.includes(hit.path)
      ? bulk.chosen.value.filter((item) => item !== hit.path)
      : [...bulk.chosen.value, hit.path];
  }

  return {
    text,
    items,
    loading,
    error,
    askCount,
    uniquePaths,
    setText,
    submit,
    removeFilter,
    refresh,
    pick,
  };
}
