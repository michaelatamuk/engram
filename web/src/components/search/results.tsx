import type { SearchController } from "../../hooks/use-search";
import { Highlight } from "../common/highlight";

export function SearchResults({
  query,
  controller,
}: {
  query: string;
  controller: SearchController;
}) {
  const { items, selecting, chosen, selected } = controller;

  return (
    <>
      {items.value?.map((hit, position) => (
        <button
          class={
            position === selected.value
              ? "hit selected"
              : selecting.value && chosen.value.includes(hit.path)
                ? "hit picked"
                : "hit"
          }
          type="button"
          key={`${hit.path}-${hit.heading}`}
          onClick={() => controller.pick(hit)}
        >
          <div class="top-row">
            <span>
              {selecting.value ? (
                <span class="pick">
                  {chosen.value.includes(hit.path) ? "✓" : "○"}
                </span>
              ) : null}
              {hit.path}
            </span>
            <span>{hit.cosine > 0 ? hit.cosine.toFixed(3) : "bm25"}</span>
          </div>
          <h3>{hit.heading || "—"}</h3>
          <p>
            <Highlight text={hit.snippet} query={query} />
          </p>
        </button>
      ))}
    </>
  );
}
