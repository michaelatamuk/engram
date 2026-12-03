import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "./api/client";
import type { Stats } from "./api/types";
import { CaptureModal, DropZone } from "./components/capture";
import { Toasts } from "./components/toasts";
import { Help, Palette } from "./components/palette";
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
import { NoteView } from "./views/note";
import { NotesView } from "./views/notes";
import { SearchView } from "./views/search";
import { SettingsView } from "./views/settings";
import { TagsView } from "./views/tags";
import { TimelineView } from "./views/timeline";

const LINKS: { label: string; target: Route }[] = [
  { label: "Search", target: { name: "search", q: "" } },
  { label: "Notes", target: { name: "notes", where: "", sort: "path" } },
  { label: "Digest", target: { name: "digest" } },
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
        applyAppearance(
          String(themeItem?.value ?? "system"),
          String(sizeItem?.value ?? "medium"),
        );
      })
      .catch(() => undefined);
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
          <a
            key={link.label}
            class="nav"
            href="#"
            aria-current={current.name === link.target.name ? "page" : undefined}
            onClick={(event) => {
              event.preventDefault();
              navigate(link.target);
            }}
          >
            <span class="dot" aria-hidden="true" />
            {link.label}
          </a>
        ))}
        <button class="nav" type="button" onClick={toggleTheme}>
          <span class="dot" aria-hidden="true" />
          {theme.value === "dark" ? "Light" : "Dark"} theme
        </button>
      </aside>

      <header class="top">
        <span class="brand">engram</span>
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

      <main
        id="main"
        class={
          current.name === "search" || current.name === "note" ? undefined : "single"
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
      </main>

      <StatusBar />
      <Palette />
      <Help />
      <CaptureModal />
      <DropZone />
      <Toasts />
    </div>
  );
}
