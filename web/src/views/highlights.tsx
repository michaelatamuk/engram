import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Annotation } from "../api/types";
import { navigate } from "../store";

export function HighlightsView() {
  const items = useSignal<Annotation[]>([]);
  const query = useSignal("");
  const error = useSignal("");
  const group = useSignal<"source" | "date" | "tag">("source");

  useEffect(() => {
    let cancelled = false;
    api
      .highlights(query.value)
      .then((data) => {
        if (!cancelled) items.value = data.items;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [query.value]);

  const groups = new Map<string, Annotation[]>();
  for (const item of items.value) {
    const key =
      group.value === "source"
        ? item.path
        : group.value === "date"
          ? item.created.slice(0, 10)
          : item.tags?.[0] ?? "untagged";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }

  return (
    <div>
      <h1>Highlights</h1>
      <div class="toolbar">
        <input
          value={query.value}
          placeholder="Search quotes and comments…"
          aria-label="Search highlights"
          onInput={(event) => {
            query.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="chip filter"
          type="button"
          onClick={() => {
            group.value =
              group.value === "source"
                ? "date"
                : group.value === "date"
                  ? "tag"
                  : "source";
          }}
        >
          Group by {group.value === "source" ? "date" : group.value === "date" ? "tag" : "source"}
        </button>
      </div>

      {error.value ? <p class="muted">{error.value}</p> : null}
      {items.value.length === 0 && !error.value ? (
        <div class="empty">
          No highlights yet. Open a saved page and select a passage.
        </div>
      ) : null}

      {[...groups.entries()].map(([key, values]) => (
        <section class="section" key={key}>
          <h2>{key}</h2>
          {values.map((item) => (
            <div class="highlight-item" key={item.id}>
              <blockquote>“{item.quote}”</blockquote>
              {item.comment ? <p>{item.comment}</p> : null}
              <p class="muted">
                {item.created.slice(0, 10)}
                {item.page ? ` · page ${item.page}` : ""}
                {item.orphaned ? " · orphaned" : ""}
                {item.tags?.length ? ` · ${item.tags.join(", ")}` : ""}
              </p>
              <div class="toolbar">
                <a
                  class="chip"
                  href={`/reader?path=${encodeURIComponent(item.path)}`}
                  onClick={(event) => {
                    event.preventDefault();
                    navigate({ name: "reader", path: item.path });
                  }}
                >
                  Open source
                </a>
                <a
                  class="chip"
                  download={`highlight-${item.id}.md`}
                  href={`/api/highlights/export?id=${item.id}`}
                >
                  Export .md
                </a>
              </div>
            </div>
          ))}
        </section>
      ))}
    </div>
  );
}
