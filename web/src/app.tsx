import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "./api/client";
import type { Stats } from "./api/types";
import { CaptureModal, DropZone } from "./components/capture";
import { Toasts } from "./components/toasts";
import { Help, Palette } from "./components/palette";
import { flushQueue, pendingCount, online } from "./lib/offline";
import {
  applyPwaUpdate,
  installEvent,
  installed,
  promptInstall,
  pwaUpdate,
  registerPwa,
} from "./lib/pwa";
import type { Route } from "./router";
import {
  applyAppearance,
  captureOpen,
  dataVersion,
  helpOpen,
  navigate,
  paletteOpen,
  route,
  searchResults,
  selected,
  startRouter,
  theme,
  toggleTheme,
} from "./store";
import { DigestView } from "./views/digest";
import { GraphLazy } from "./views/graph-lazy";
import { HighlightsView } from "./views/highlights";
import { NoteView } from "./views/note";
import { NotesView } from "./views/notes";
import { ReaderView } from "./views/reader";
import { ReadingView } from "./views/reading";
import { ReviewView } from "./views/review";
import { SearchView } from "./views/search";
import { SettingsView } from "./views/settings";
import { TagsView } from "./views/tags";
import { TimelineView } from "./views/timeline";

const LINKS: { label: string; target: Route }[] = [
  { label: "Search", target: { name: "search", q: "" } },
  { label: "Notes", target: { name: "notes", where: "", sort: "path" } },
  { label: "Reading", target: { name: "reading" } },
  { label: "Digest", target: { name: "digest" } },
  { label: "Review", target: { name: "review" } },
  { label: "Highlights", target: { name: "highlights" } },
  { label: "Tags", target: { name: "tags" } },
  { label: "Timeline", target: { name: "timeline", tag: "" } },
  { label: "Graph", target: { name: "graph", path: "" } },
  { label: "Settings", target: { name: "settings" } },
];

function StatusBar() {
  const stats = useSignal<Stats | null>(null);

  useEffect(() => {
    api
      .stats()
      .then((data) => {
        stats.value = data;
      })
      .catch(() => undefined);
  }, [dataVersion.value]);

  return (
    <footer class="statusbar">
      <span>
        {stats.value
          ? `${stats.value.files} files · ${stats.value.chunks} passages`
          : "index unavailable"}
      </span>
      {stats.value ? <span>{stats.value.embedder}</span> : null}
    </footer>
  );
}

export function App() {
  const mobileMenu = useSignal(false);
  useEffect(() => startRouter(), []);

  useEffect(() => {
    api
      .settings()
      .then((data) => {
        const themeItem = data.settings.find(
          (item) => item.key === "appearance.theme",
        );
        const sizeItem = data.settings.find(
          (item) => item.key === "appearance.text_size",
        );
        const pwaItem = data.settings.find(
          (item) => item.key === "privacy.offline_app",
        );
        applyAppearance(
          String(themeItem?.value ?? "system"),
          String(sizeItem?.value ?? "medium"),
        );
        void registerPwa(Boolean(pwaItem?.value));
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (online.value) void flushQueue();
  }, []);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      const typing =
        target?.tagName === "INPUT" || target?.tagName === "TEXTAREA";

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        paletteOpen.value = !paletteOpen.value;
        return;
      }

      if (
        ((event.metaKey || event.ctrlKey) &&
          event.shiftKey &&
          event.key.toLowerCase() === "n") ||
        (event.altKey && event.key.toLowerCase() === "n")
      ) {
        event.preventDefault();
        captureOpen.value = true;
        return;
      }

      if (event.key === "Escape") {
        paletteOpen.value = false;
        helpOpen.value = false;
        captureOpen.value = false;
        mobileMenu.value = false;
        return;
      }

      if (typing) return;

      if (event.key === "/") {
        event.preventDefault();
        navigate({ name: "search", q: "" });
        window.setTimeout(
          () =>
            document.querySelector<HTMLInputElement>(".searchbar input")?.focus(),
          0,
        );
        return;
      }

      if (event.key === "?") {
        helpOpen.value = !helpOpen.value;
        return;
      }

      if (route.value.name !== "search") return;

      if (event.key === "j") {
        selected.value = Math.min(
          selected.value + 1,
          Math.max(searchResults.value.length - 1, 0),
        );
      } else if (event.key === "k") {
        selected.value = Math.max(selected.value - 1, 0);
      } else if (event.key === "Enter") {
        const hit = searchResults.value[selected.value];
        if (hit) navigate({ name: "note", path: hit.path });
      }
    };

    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const current = route.value;

  return (
    <div class="app">
      <a class="skip" href="#main">
        Skip to content
      </a>

      <aside class="side" aria-label="Primary">
        {LINKS.map((link) => (
          <button
            key={link.label}
            class="nav"
            type="button"
            aria-current={current.name === link.target.name ? "page" : undefined}
            onClick={() => navigate(link.target)}
          >
            <span class="dot" aria-hidden="true" />
            {link.label}
          </button>
        ))}
        <button class="nav" type="button" onClick={toggleTheme}>
          <span class="dot" aria-hidden="true" />
          {theme.value === "dark" ? "Light" : "Dark"} theme
        </button>
      </aside>

      <header class="top">
        <span class="brand">engram</span>
        {!online.value ? <span class="chip offline">offline</span> : null}
        {pendingCount.value > 0 ? (
          <span class="chip pending">{pendingCount.value} waiting</span>
        ) : null}
        {installEvent.value && !installed.value ? (
          <button
            class="button ghost install-button"
            type="button"
            onClick={() => {
              void promptInstall().then((outcome) => {
                if (outcome === "accepted") installed.value = true;
              });
            }}
          >
            Install app
          </button>
        ) : null}
        <button
          class="button ghost capture-button"
          type="button"
          onClick={() => {
            captureOpen.value = true;
          }}
        >
          Capture <span class="muted">Ctrl+Shift+N</span>
        </button>
        <span class="muted">{current.name}</span>
      </header>

      {pwaUpdate.value ? (
        <div class="pwa-update panel" role="status">
          <span>A new version of engram is ready.</span>
          <button class="button" type="button" onClick={applyPwaUpdate}>
            Reload
          </button>
        </div>
      ) : null}

      <main
        id="main"
        class={
          current.name === "search" ||
          current.name === "note" ||
          current.name === "reader"
            ? undefined
            : "single"
        }
      >
        {current.name === "search" ? <SearchView query={current.q} /> : null}
        {current.name === "note" ? <NoteView path={current.path} /> : null}
        {current.name === "digest" ? <DigestView /> : null}
        {current.name === "settings" ? <SettingsView /> : null}
        {current.name === "tags" ? <TagsView /> : null}
        {current.name === "timeline" ? <TimelineView tag={current.tag} /> : null}
        {current.name === "graph" ? <GraphLazy path={current.path} /> : null}
        {current.name === "notes" ? (
          <NotesView where={current.where} sort={current.sort} />
        ) : null}
        {current.name === "reading" ? <ReadingView /> : null}
        {current.name === "reader" ? <ReaderView path={current.path} /> : null}
        {current.name === "highlights" ? <HighlightsView /> : null}
        {current.name === "review" ? <ReviewView /> : null}
      </main>

      <nav class="bottom-nav" aria-label="Mobile">
        <button
          type="button"
          class={current.name === "search" ? "active" : ""}
          onClick={() => navigate({ name: "search", q: "" })}
        >
          Search
        </button>
        <button
          type="button"
          class={current.name === "notes" ? "active" : ""}
          onClick={() => navigate({ name: "notes", where: "", sort: "path" })}
        >
          Notes
        </button>
        <button
          type="button"
          class="capture-fab"
          aria-label="Quick capture"
          onClick={() => {
            captureOpen.value = true;
          }}
        >
          +
        </button>
        <button
          type="button"
          class={current.name === "digest" ? "active" : ""}
          onClick={() => navigate({ name: "digest" })}
        >
          Digest
        </button>
        <button
          type="button"
          aria-expanded={mobileMenu.value}
          onClick={() => {
            mobileMenu.value = !mobileMenu.value;
          }}
        >
          Menu
        </button>
      </nav>

      {mobileMenu.value ? (
        // biome-ignore lint/a11y/noStaticElementInteractions: the backdrop is a pointer-only dismiss target; the sheet buttons and Escape close it.
        <div
          class="sheet-backdrop"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) mobileMenu.value = false;
          }}
        >
          <aside class="sheet" aria-label="More pages">
            {LINKS.filter(
              (link) =>
                !["Search", "Notes", "Digest"].includes(link.label),
            ).map((link) => (
              <button
                type="button"
                class="nav"
                key={link.label}
                onClick={() => {
                  mobileMenu.value = false;
                  navigate(link.target);
                }}
              >
                <span class="dot" aria-hidden="true" />
                {link.label}
              </button>
            ))}
            <button
              class="nav"
              type="button"
              onClick={() => {
                mobileMenu.value = false;
                toggleTheme();
              }}
            >
              <span class="dot" aria-hidden="true" />
              {theme.value === "dark" ? "Light" : "Dark"} theme
            </button>
            {installEvent.value && !installed.value ? (
              <button
                class="nav"
                type="button"
                onClick={() => {
                  mobileMenu.value = false;
                  void promptInstall().then((outcome) => {
                    if (outcome === "accepted") installed.value = true;
                  });
                }}
              >
                <span class="dot" aria-hidden="true" />
                Install app
              </button>
            ) : null}
          </aside>
        </div>
      ) : null}

      <StatusBar />
      <Palette />
      <Help />
      <CaptureModal />
      <DropZone />
      <Toasts />
    </div>
  );
}
