import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Highlight } from "../api/types";
import { BrowseTabs } from "../components/app/browse-tabs";
import { Page } from "../components/app/page";
import { relativeDate } from "../lib/dates";
import { navigate } from "../store";

export function HighlightsView() {
  const items = useSignal<Highlight[]>([]);
  const error = useSignal("");
  const group = useSignal<"source" | "date" | "tag">("source");
  const source = useSignal("");
  const tag = useSignal("");
  const period = useSignal("any");
  const orphaned = useSignal(false);

  useEffect(() => {
    let cancelled = false;
    api
      .highlights()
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
  }, []);

  const sources = [...new Set(items.value.map((item) => item.path))].sort();
  const tags = [
    ...new Set(items.value.flatMap((item) => item.tags ?? [])),
  ].sort();

  const cutoff =
    period.value === "any"
      ? 0
      : Date.now() - Number(period.value) * 24 * 60 * 60 * 1000;
  const filtered = items.value.filter((item) => {
    if (source.value && item.path !== source.value) return false;
    if (tag.value && !(item.tags ?? []).includes(tag.value)) return false;
    if (cutoff && new Date(item.created).getTime() < cutoff) return false;
    if (orphaned.value && !item.orphaned) return false;
    return true;
  });
  const filtering =
    Boolean(source.value) ||
    Boolean(tag.value) ||
    period.value !== "any" ||
    orphaned.value;

  const groups = new Map<string, Highlight[]>();
  for (const item of filtered) {
    const key =
      group.value === "source"
        ? item.path
        : group.value === "date"
          ? item.created.slice(0, 10)
          : item.tags?.[0] ?? "untagged";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }

  const clear = () => {
    source.value = "";
    tag.value = "";
    period.value = "any";
    orphaned.value = false;
  };

  return (
    <Page
      title="Highlights"
      tabs={<BrowseTabs />}
      description="Passages you marked while reading. Search finds them too."
      tools={
        <>
          <select
            aria-label="Filter by source"
            value={source.value}
            onChange={(event) => {
              source.value = (event.currentTarget as HTMLSelectElement).value;
            }}
          >
            <option value="">All sources</option>
            {sources.map((path) => (
              <option value={path} key={path}>
                {path}
              </option>
            ))}
          </select>
          {tags.length > 0 ? (
            <select
              aria-label="Filter by tag"
              value={tag.value}
              onChange={(event) => {
                tag.value = (event.currentTarget as HTMLSelectElement).value;
              }}
            >
              <option value="">All tags</option>
              {tags.map((item) => (
                <option value={item} key={item}>
                  {item}
                </option>
              ))}
            </select>
          ) : null}
          <select
            aria-label="Filter by date"
            value={period.value}
            onChange={(event) => {
              period.value = (event.currentTarget as HTMLSelectElement).value;
            }}
          >
            <option value="any">Any time</option>
            <option value="7">Last 7 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </select>
          <button
            class="chip filter"
            type="button"
            aria-pressed={orphaned.value}
            onClick={() => {
              orphaned.value = !orphaned.value;
            }}
          >
            Orphaned
          </button>
          <select
            aria-label="Group highlights by"
            value={group.value}
            onChange={(event) => {
              group.value = (event.currentTarget as HTMLSelectElement)
                .value as "source" | "date" | "tag";
            }}
          >
            <option value="source">Group by source</option>
            <option value="date">Group by date</option>
            <option value="tag">Group by tag</option>
          </select>
          {filtering ? (
            <button class="button ghost" type="button" onClick={clear}>
              Clear filters
            </button>
          ) : null}
        </>
      }
    >
      {error.value ? <p class="muted">{error.value}</p> : null}
      {items.value.length === 0 && !error.value ? (
        <div class="empty">
          No highlights yet. Open a saved page and select a passage.
        </div>
      ) : null}
      {items.value.length > 0 && filtered.length === 0 ? (
        <div class="empty">
          <p>No highlights match these filters.</p>
          <button class="button ghost" type="button" onClick={clear}>
            Clear filters
          </button>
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
                {relativeDate(item.created)}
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
    </Page>
  );
}
