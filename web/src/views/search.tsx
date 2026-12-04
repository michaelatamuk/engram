import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Highlight, TagCount } from "../api/types";
import { SourcePanel } from "../components/answer/source";
import { Page } from "../components/app/page";
import { SearchControls } from "../components/search/controls";
import { SearchResults } from "../components/search/results";
import { SearchSidebar } from "../components/search/sidebar";
import { useSearch } from "../hooks/use-search";
import { navigate } from "../store";

type Scope = "all" | "notes" | "highlights" | "tags";

export function SearchView({ query }: { query: string }) {
  const controller = useSearch(query);
  const scope = useSignal<Scope>("all");
  const highlights = useSignal<Highlight[]>([]);
  const tags = useSignal<TagCount[]>([]);

  useEffect(() => {
    const text = query.trim();
    scope.value = "all";
    if (!text) {
      highlights.value = [];
      tags.value = [];
      return;
    }

    let cancelled = false;
    Promise.all([api.highlights(text), api.tags()])
      .then(([found, all]) => {
        if (cancelled) return;
        highlights.value = found.items;
        const needle = text.toLowerCase();
        tags.value = all.items.filter((item) =>
          item.tag.toLowerCase().includes(needle),
        );
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [query]);

  const noteCount = controller.uniquePaths.length;
  const tabs: { id: Scope; label: string; count: number }[] = [
    { id: "all", label: "All", count: noteCount + highlights.value.length },
    { id: "notes", label: "Notes", count: noteCount },
    { id: "highlights", label: "Highlights", count: highlights.value.length },
    { id: "tags", label: "Tags", count: tags.value.length },
  ];
  const showNotes = scope.value === "all" || scope.value === "notes";
  const showHighlights =
    scope.value === "all" || scope.value === "highlights";
  const showTags = scope.value === "all" || scope.value === "tags";

  return (
    <Page
      class="search-page"
      title="Search"
      description={
        query.trim()
          ? `Results for “${query.trim()}”`
          : "Type in the search field above, then press Enter or ask a cited question."
      }
    >
      <div class="search-layout">
        <div class="search-main">
          <SearchControls query={query} controller={controller} />

          <div class="search-head">
            {query.trim() ? (
              <div class="scope-tabs" role="tablist" aria-label="Result types">
                {tabs.map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={scope.value === tab.id}
                    class={
                      scope.value === tab.id ? "scope-tab on" : "scope-tab"
                    }
                    onClick={() => {
                      scope.value = tab.id;
                    }}
                  >
                    {tab.label}
                    <span class="count">{tab.count}</span>
                  </button>
                ))}
              </div>
            ) : (
              <span />
            )}
            <div class="search-ask">
              <span class="ask-hint">
                Written from your notes, with citations
              </span>
              <button
                class="button ghost"
                type="button"
                disabled={!query.trim()}
                title="Write an answer to this query using your notes, with citations"
                onClick={() => {
                  controller.askCount.value += 1;
                }}
              >
                Generate answer
              </button>
            </div>
          </div>

      {showNotes ? (
        <SearchResults query={query} controller={controller} />
      ) : null}

      {showHighlights && highlights.value.length > 0 ? (
        <section class="search-group">
          <h2>
            Highlights <span class="count">{highlights.value.length}</span>
          </h2>
          <ul class="search-highlights">
            {highlights.value.map((item) => (
              <li key={item.id}>
                <blockquote>{item.quote}</blockquote>
                {item.comment ? <p>{item.comment}</p> : null}
                <a
                  href={`/reader?path=${encodeURIComponent(item.path)}`}
                  onClick={(event) => {
                    event.preventDefault();
                    navigate({ name: "reader", path: item.path });
                  }}
                >
                  {item.path}
                </a>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {showTags && tags.value.length > 0 ? (
        <section class="search-group">
          <h2>
            Tags <span class="count">{tags.value.length}</span>
          </h2>
          <div class="chips">
            {tags.value.map((item) => (
              <button
                class="chip filter"
                type="button"
                key={item.tag}
                onClick={() =>
                  navigate({ name: "search", q: `tag:${item.tag}` })
                }
              >
                {item.tag} <span class="muted">· {item.count}</span>
              </button>
            ))}
          </div>
        </section>
      ) : null}

      {scope.value === "all" &&
      query.trim() &&
      !controller.loading.value &&
      noteCount === 0 &&
      highlights.value.length === 0 &&
      tags.value.length === 0 ? (
        <div class="empty">
          Nothing matches “{query.trim()}”. Try a shorter query.
        </div>
      ) : null}

          <SourcePanel />
        </div>
        <aside class="panel search-side">
          <SearchSidebar controller={controller} />
        </aside>
      </div>
    </Page>
  );
}
