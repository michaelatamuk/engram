import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { TagCount } from "../api/types";
import { BrowseTabs } from "../components/app/browse-tabs";
import { Page } from "../components/app/page";
import { navigate } from "../store";

export function TagsView() {
  const items = useSignal<TagCount[]>([]);
  const error = useSignal("");

  useEffect(() => {
    api
      .tags()
      .then((data) => {
        items.value = data.items;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });
  }, []);

  return (
    <Page
      title="Tags"
      tabs={<BrowseTabs />}
      description="Every tag in the vault. Click one to search for it."
    >
      {error.value ? <p class="muted">{error.value}</p> : null}
      {items.value.length === 0 && !error.value ? (
        <div class="empty">No tags yet. Add one in a note.</div>
      ) : (
        <>
          <div class="chips">
            {items.value.map((item) => (
              <button
                class="chip filter"
                type="button"
                key={item.tag}
                onClick={() => navigate({ name: "search", q: `tag:${item.tag}` })}
              >
                {item.tag} <span class="muted">· {item.count}</span>
              </button>
            ))}
          </div>
          <p class="muted" style="margin-top:16px">
            <a
              href="/timeline"
              onClick={(event) => {
                event.preventDefault();
                navigate({ name: "timeline", tag: "" });
              }}
            >
              See the timeline
            </a>
          </p>
        </>
      )}
    </Page>
  );
}
