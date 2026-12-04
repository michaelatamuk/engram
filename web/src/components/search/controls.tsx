import { AnswerPanel } from "../answer/panel";
import type { SearchController } from "../../hooks/use-search";

export function SearchControls({
  query,
  controller,
}: {
  query: string;
  controller: SearchController;
}) {
  const { text, askCount, loading, error, items, uniquePaths } = controller;
  const filters = query
    .split(/\s+/)
    .filter((token) => /^(path|tag|after|before):/.test(token));

  return (
    <>
      <form
        class="searchbar"
        onSubmit={(event) => {
          event.preventDefault();
          controller.submit();
        }}
      >
        <input
          value={text.value}
          aria-label="Search your vault"
          placeholder="Search your vault…"
          onInput={(event) => {
            controller.setText(
              (event.currentTarget as HTMLInputElement).value,
            );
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

      {items.value && items.value.length > 0 ? (
        <p class="result-count muted">
          {items.value.length} passages · {uniquePaths.length} notes
        </p>
      ) : null}

      <AnswerPanel question={query} request={askCount.value} />

      {filters.length > 0 ? (
        <div class="chips">
          {filters.map((token) => (
            <button
              class="chip filter"
              type="button"
              key={token}
              title="Remove this filter"
              onClick={() => controller.removeFilter(token)}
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
        <div class="empty">
          <p>Nothing found.</p>
          <p class="muted">
            Try fewer words, remove a filter, or use a broader term. Examples:
            atlas, decision, meeting notes.
          </p>
          {filters.length > 0 ? (
            <p class="muted">Active filters: {filters.join(" ")}</p>
          ) : null}
        </div>
      ) : null}
    </>
  );
}
