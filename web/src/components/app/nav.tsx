import type { Signal } from "@preact/signals";

import { installEvent, installed, promptInstall } from "../../lib/pwa";
import type { Route } from "../../router";
import { captureOpen, navigate, theme, toggleTheme } from "../../store";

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

export function SideNav({ current }: { current: Route }) {
  return (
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
  );
}

export function BottomNav({
  current,
  mobileMenu,
}: {
  current: Route;
  mobileMenu: Signal<boolean>;
}) {
  return (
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
  );
}

export function MobileMenu({
  mobileMenu,
}: {
  mobileMenu: Signal<boolean>;
}) {
  if (!mobileMenu.value) return null;

  return (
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
          (link) => !["Search", "Notes", "Digest"].includes(link.label),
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
  );
}
