import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { TimelineMonth } from "../api/types";
import { BrowseTabs } from "../components/app/browse-tabs";
import { Page } from "../components/app/page";
import { navigate } from "../store";

export function TimelineView({ tag }: { tag: string }) {
  const months = useSignal<TimelineMonth[]>([]);
  const error = useSignal("");

  useEffect(() => {
    let cancelled = false;
    api
      .timeline(tag || undefined)
      .then((data) => {
        if (!cancelled) months.value = data.months;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [tag]);

  return (
    <Page
      title="Timeline"
      tabs={<BrowseTabs />}
      description={
        tag
          ? `Notes tagged ${tag}, by month.`
          : "Notes by month of last change."
      }
      tools={
        tag ? (
          <button
            class="chip filter"
            type="button"
            onClick={() => navigate({ name: "timeline", tag: "" })}
          >
            tag:{tag} ×
          </button>
        ) : undefined
      }
    >
      {error.value ? <p class="muted">{error.value}</p> : null}
      {months.value.length === 0 && !error.value ? (
        <div class="empty">Nothing here yet.</div>
      ) : null}

      {months.value.map((month) => (
        <section class="section" key={month.month}>
          <h2>{month.month}</h2>
          <ul>
            {month.items.map((item) => (
              <li key={item.path}>
                <span class="muted">{item.date}</span>{" "}
                <a
                  href={`/note?path=${encodeURIComponent(item.path)}`}
                  onClick={(event) => {
                    event.preventDefault();
                    navigate({ name: "note", path: item.path });
                  }}
                >
                  {item.path}
                </a>
              </li>
            ))}
          </ul>
        </section>
      ))}
    </Page>
  );
}
