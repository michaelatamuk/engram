import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { ReadingItem } from "../api/types";
import { Page } from "../components/app/page";
import { navigate } from "../store";

export function ReadingView() {
  const items = useSignal<ReadingItem[]>([]);
  const url = useSignal("");
  const author = useSignal("");
  const busy = useSignal(false);
  const error = useSignal("");
  const showDone = useSignal(false);
  const adding = useSignal(false);

  const load = () =>
    api
      .reading()
      .then((data) => {
        items.value = data.items;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });

  useEffect(() => {
    void load();
  }, []);

  async function save() {
    if (!url.value.trim()) return;
    busy.value = true;
    error.value = "";
    try {
      const result = await api.saveReading(url.value.trim(), author.value.trim());
      if (result.error) {
        error.value = result.error;
        return;
      }
      url.value = "";
      author.value = "";
      await load();
      if (result.path) navigate({ name: "reader", path: result.path });
    } finally {
      busy.value = false;
    }
  }

  return (
    <Page
      title="Library"
      description="Saved pages and PDFs, stored in the vault. Open one to read and highlight; highlights join search and reviews."
      actions={
        <button
          class="button"
          type="button"
          onClick={() => {
            adding.value = !adding.value;
          }}
        >
          {adding.value ? "Close" : "Add page"}
        </button>
      }
      tools={
        <div class="toolbar">
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              showDone.value = !showDone.value;
            }}
          >
            {showDone.value ? "Hide finished" : "Show finished"}
          </button>
        </div>
      }
    >
      {adding.value ? (
        <div class="panel">
          <h2>Add a page</h2>
          <div class="toolbar">
            <input
              value={url.value}
              placeholder="https://…"
              aria-label="URL to save for reading"
              onInput={(event) => {
                url.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <input
              value={author.value}
              placeholder="author (optional)"
              aria-label="Author"
              onInput={(event) => {
                author.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button
              class="button"
              type="button"
              onClick={save}
              disabled={busy.value}
            >
              {busy.value ? "Saving…" : "Save"}
            </button>
          </div>
          {error.value ? (
            <p class="panel warning" role="alert">
              {error.value}
            </p>
          ) : null}
        </div>
      ) : null}

      {items.value.length === 0 ? (
        <div class="empty">
          Nothing saved yet. Add a page to start your library.
        </div>
      ) : (
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Title</th>
                <th>Status</th>
                <th>Highlights</th>
                <th>Saved</th>
              </tr>
            </thead>
            <tbody>
              {items.value
                .filter((item) => showDone.value || item.status !== "done")
                .map((item) => (
                <tr key={item.path}>
                  <td>
                    <a
                      href={`/reader?path=${encodeURIComponent(item.path)}`}
                      onClick={(event) => {
                        event.preventDefault();
                        navigate({ name: "reader", path: item.path });
                      }}
                    >
                      {item.title}
                    </a>
                    {item.author ? (
                      <span class="muted"> · {item.author}</span>
                    ) : null}
                  </td>
                  <td>
                    <span class="chip">{item.status}</span>
                  </td>
                  <td>{item.highlights}</td>
                  <td class="muted">{item.saved.slice(0, 10)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Page>
  );
}
