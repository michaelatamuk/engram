import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Hit } from "../api/types";
import { Highlight } from "../components/highlight";
import { navigate, searchResults, selected } from "../store";

export function SearchView({ query }: { query: string }) {
  const text = useSignal(query);
  const items = useSignal<Hit[] | null>(null);
  const loading = useSignal(false);
  const error = useSignal("");

  useEffect(() => {
    text.value = query;
  }, [query]);

  useEffect(() => {
    if (!query.trim()) {
      return;
    }

    let cancelled = false;
    loading.value = true;
    error.value = "";

    api
      .search(query)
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
    };
  }, [query]);

  useEffect(() => {
    document.querySelector(".hit.selected")?.scrollIntoView({ block: "nearest" });
  }, [selected.value]);

  return (
    <>
      <div>
        <form
          class="searchbar"
          onSubmit={(event) => {
            event.preventDefault();
            const value = text.value.trim();
            if (value) navigate({ name: "search", q: value });
          }}
        >
          <input
            value={text.value}
            aria-label="Search your vault"
            placeholder="Search your vault…"
            onInput={(event) => {
              text.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
          <button class="button" type="submit">
            Search
          </button>
        </form>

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

      <aside class="panel">
        <h2>Results</h2>
        <p class="muted">{items.value?.length ?? 0} passages</p>
      </aside>
    </>
  );
}
