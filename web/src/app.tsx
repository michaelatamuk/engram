import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "./api/client";
import type { Stats } from "./api/types";
import { Toasts } from "./components/toasts";
import type { Route } from "./router";
import { navigate, route, startRouter, theme, toggleTheme } from "./store";
import { DigestView } from "./views/digest";
import { NoteView } from "./views/note";
import { SearchView } from "./views/search";
import { SettingsView } from "./views/settings";

const LINKS: { label: string; target: Route }[] = [
  { label: "Search", target: { name: "search", q: "" } },
  { label: "Digest", target: { name: "digest" } },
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
  }, []);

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
        <span class="muted">{current.name}</span>
      </header>

      <main id="main" class={current.name === "search" ? undefined : "single"}>
        {current.name === "search" ? <SearchView query={current.q} /> : null}
        {current.name === "note" ? <NoteView path={current.path} /> : null}
        {current.name === "digest" ? <DigestView /> : null}
        {current.name === "settings" ? <SettingsView /> : null}
      </main>

      <StatusBar />
      <Toasts />
    </div>
  );
}
