import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import type { ReadingItem } from "../api/types";
import type { ImportKind } from "../api/endpoints/imports";
import { Page } from "../components/app/page";
import { navigate, pushToast } from "../store";

const CODE = [
  "py",
  "ts",
  "tsx",
  "js",
  "jsx",
  "go",
  "rs",
  "java",
  "c",
  "cpp",
  "h",
  "md",
  "txt",
];

function kindOf(name: string): ImportKind | null {
  const extension = name.split(".").pop()?.toLowerCase() ?? "";
  if (extension === "epub") return "epub";
  if (extension === "vtt" || extension === "srt") return "transcript";
  if (extension === "csv") return "csv";
  if (extension === "eml") return "email";
  if (extension === "mbox") return "mbox";
  if (extension === "sqlite" || extension === "db") return "history";
  if (extension === "opml") return "feeds";
  if (extension === "xml" || extension === "rss" || extension === "atom") {
    return "rss";
  }
  if (extension === "html" || extension === "htm") return "bookmarks";
  if (extension === "json") return "chat";
  if (["png", "jpg", "jpeg", "webp", "gif"].includes(extension)) {
    return "image";
  }
  if (CODE.includes(extension)) return "code";
  return null;
}

export function ReadingView() {
  const items = useSignal<ReadingItem[]>([]);
  const url = useSignal("");
  const author = useSignal("");
  const busy = useSignal(false);
  const error = useSignal("");
  const showDone = useSignal(false);
  const adding = useSignal(false);
  const importInput = useRef<HTMLInputElement>(null);
  const importing = useSignal(false);
  const feedOpen = useSignal(false);
  const feedUrl = useSignal("");
  const feedBusy = useSignal(false);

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

  async function importFile(file: File) {
    const kind = kindOf(file.name);
    if (!kind) {
      error.value =
        "Choose an EPUB, transcript, CSV, code, email, bookmark, feed, chat or image file.";
      return;
    }
    importing.value = true;
    error.value = "";
    try {
      await api.importFile(kind, file);
      pushToast(`Imported ${file.name}`);
      if (kind === "epub" || kind === "transcript") await load();
      if (importInput.current) importInput.current.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      importing.value = false;
    }
  }

  async function fetchFeed() {
    if (!feedUrl.value.trim()) return;
    feedBusy.value = true;
    error.value = "";
    try {
      const result = await api.refreshFeed(feedUrl.value.trim());
      pushToast(
        `${result.imported} new ${
          result.imported === 1 ? "article" : "articles"
        } from ${result.feed}`,
      );
      feedUrl.value = "";
      feedOpen.value = false;
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      feedBusy.value = false;
    }
  }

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
        <>
          <button
            class="button ghost"
            type="button"
            disabled={importing.value}
            onClick={() => importInput.current?.click()}
          >
            {importing.value ? "Importing…" : "Import file"}
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              feedOpen.value = !feedOpen.value;
            }}
          >
            {feedOpen.value ? "Close" : "Add feed"}
          </button>
          <button
            class="button"
            type="button"
            onClick={() => {
              adding.value = !adding.value;
            }}
          >
            {adding.value ? "Close" : "Add page"}
          </button>
          <input
            ref={importInput}
            class="visually-hidden"
            type="file"
            aria-label="Import a source file"
            accept=".epub,.vtt,.srt,.csv,.eml,.mbox,.sqlite,.db,.opml,.xml,.rss,.atom,.html,.htm,.json,.txt,.md,.py,.ts,.tsx,.js,.jsx,.go,.rs,.java,.c,.cpp,.h,.png,.jpg,.jpeg,.webp,.gif"
            onChange={(event) => {
              const file = (event.currentTarget as HTMLInputElement).files?.[0];
              if (file) void importFile(file);
            }}
          />
        </>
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
      {feedOpen.value ? (
        <div class="panel">
          <h2>Add a feed</h2>
          <div class="toolbar">
            <input
              value={feedUrl.value}
              placeholder="https://example.com/feed.xml"
              aria-label="Feed URL"
              onInput={(event) => {
                feedUrl.value = (event.currentTarget as HTMLInputElement).value;
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  void fetchFeed();
                }
              }}
            />
            <button
              class="button"
              type="button"
              disabled={feedBusy.value}
              onClick={() => void fetchFeed()}
            >
              {feedBusy.value ? "Fetching…" : "Fetch latest"}
            </button>
          </div>
        </div>
      ) : null}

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
        </div>
      ) : null}

      {error.value ? (
        <p class="panel warning" role="alert">
          {error.value}
        </p>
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
