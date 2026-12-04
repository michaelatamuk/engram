import type { Signal } from "@preact/signals";

import { installEvent, installed, promptInstall } from "../../lib/pwa";
import type { Route } from "../../router";
import { captureOpen, navigate, theme, toggleTheme } from "../../store";

type NavLink = { label: string; target: Route };

const PRIMARY: NavLink[] = [
  { label: "Search", target: { name: "search", q: "" } },
  { label: "Notes", target: { name: "notes", where: "", sort: "path" } },
  { label: "Reading", target: { name: "reading" } },
  { label: "Review", target: { name: "review" } },
  { label: "Digest", target: { name: "digest" } },
  { label: "Settings", target: { name: "settings" } },
];

const SECONDARY: NavLink[] = [
  { label: "Highlights", target: { name: "highlights" } },
  { label: "Tags", target: { name: "tags" } },
  { label: "Timeline", target: { name: "timeline", tag: "" } },
  { label: "Graph", target: { name: "graph", path: "" } },
];

const MOBILE: NavLink[] = [
  { label: "Reading", target: { name: "reading" } },
  { label: "Review", target: { name: "review" } },
  { label: "Settings", target: { name: "settings" } },
  ...SECONDARY,
];

function NavButton({ link, current }: { link: NavLink; current: Route }) {
  return (
    <button
      class="nav"
      type="button"
      aria-current={current.name === link.target.name ? "page" : undefined}
      onClick={() => navigate(link.target)}
    >
      {link.label}
    </button>
  );
}

export function SideNav({ current }: { current: Route }) {
  return (
    <aside class="side" aria-label="Primary">
      <div class="side-brand">engram</div>
      {PRIMARY.map((link) => (
        <NavButton key={link.label} link={link} current={current} />
      ))}
      <div class="nav-group-label">More</div>
      {SECONDARY.map((link) => (
        <NavButton key={link.label} link={link} current={current} />
      ))}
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
        <header class="modal-head">
          <h2>Menu</h2>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              mobileMenu.value = false;
            }}
          >
            Close
          </button>
        </header>
        {MOBILE.map((link) => (
          <button
            type="button"
            class="nav"
            key={link.label}
            onClick={() => {
              mobileMenu.value = false;
              navigate(link.target);
            }}
          >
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
            Install app
          </button>
        ) : null}
      </aside>
    </div>
  );
}
