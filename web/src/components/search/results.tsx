import type { SearchController } from "../../hooks/use-search";
import { groupHits, whyMatched } from "../../lib/search-groups";
import { Highlight } from "../common/highlight";

export function SearchResults({
  query,
  controller,
}: {
  query: string;
  controller: SearchController;
}) {
  const { items, selecting, chosen, selected } = controller;
  const groups = groupHits(items.value ?? []);

  return (
    <>
      {groups.map((group, position) => {
        const lead = group.lead;
        const score = lead.cosine > 0 ? lead.cosine.toFixed(3) : "bm25";
        const meta =
          group.hits.length > 1
            ? `${group.hits.length} passages · ${score}`
            : score;
        return (
          <button
            class={
              position === selected.value
                ? "hit selected"
                : selecting.value && chosen.value.includes(group.path)
                  ? "hit picked"
                  : "hit"
            }
            type="button"
            key={group.path}
            onClick={() => controller.pick(lead)}
          >
            <div class="top-row">
              <span>
                {selecting.value ? (
                  <span class="pick">
                    {chosen.value.includes(group.path) ? "✓" : "◯"}
                  </span>
                ) : null}
                {group.path}
              </span>
              <span>{meta}</span>
            </div>
            <h3>{lead.heading || "—"}</h3>
            <p>
              <Highlight text={lead.snippet} query={query} />
            </p>
            <p class="muted">{whyMatched(lead)}</p>
          </button>
        );
      })}
    </>
  );
}
