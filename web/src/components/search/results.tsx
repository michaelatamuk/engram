import type { SearchController } from "../../hooks/use-search";
import { cleanSnippet, groupHits } from "../../lib/search-groups";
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
        const current = position === selected.value;
        return (
          <a
            class={
              current
                ? "hit selected"
                : selecting.value && chosen.value.includes(group.path)
                  ? "hit picked"
                  : "hit"
            }
            href={`/note?path=${encodeURIComponent(group.path)}`}
            aria-current={current ? "true" : undefined}
            key={group.path}
            onClick={(event) => {
              if (selecting.value) {
                event.preventDefault();
                controller.pick(lead);
                return;
              }
              if (
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.button !== 0
              ) {
                return;
              }
              event.preventDefault();
              controller.pick(lead);
            }}
          >
            <h3>{lead.heading || group.path}</h3>
            <p>
              <Highlight text={cleanSnippet(lead.snippet)} query={query} />
            </p>
            <div class="top-row">
              <span>{group.path}</span>
              <span>
                {group.hits.length > 1
                  ? `${group.hits.length} passages`
                  : ""}
              </span>
            </div>
          </a>
        );
      })}
    </>
  );
}
