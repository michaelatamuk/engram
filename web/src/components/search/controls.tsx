import { AnswerPanel } from "../answer/panel";
import type { SearchController } from "../../hooks/use-search";

export function SearchControls({
  query,
  controller,
}: {
  query: string;
  controller: SearchController;
}) {
  const { askCount, loading, error, items, uniquePaths } = controller;
  const filters = query
    .split(/\s+/)
    .filter((token) => /^(path|tag|after|before):/.test(token));

  return (
    <>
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
    </>
  );
}
