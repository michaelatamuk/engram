import type { Signal } from "@preact/signals";

import { installEvent, installed, promptInstall } from "../../lib/pwa";
import type { Route } from "../../router";
import { captureOpen, navigate, theme, toggleTheme } from "../../store";

type NavLink = { label: string; target: Route };

const PRIMARY: NavLink[] = [
  { label: "Today", target: { name: "digest" } },
  { label: "Notes", target: { name: "notes", where: "", sort: "path" } },
  { label: "Library", target: { name: "reading" } },
  { label: "Review", target: { name: "review" } },
];

const UTILITY: NavLink[] = [
  { label: "Settings", target: { name: "settings" } },
];

const MOBILE: NavLink[] = [
  { label: "Today", target: { name: "digest" } },
  { label: "Library", target: { name: "reading" } },
  { label: "Review", target: { name: "review" } },
];

function NavButton({ link, current }: { link: NavLink; current: Route }) {
  return (
    <button
      class="nav"
      type="button"
      aria-current={current.name === link.target.name ? "page" : undefined}
      onClick={() => navigate(link.target)}
    >
      <span class="dot" aria-hidden="true" />
      {link.label}
    </button>
  );
}

export function SideNav({ current }: { current: Route }) {
  return (
    <aside class="side" aria-label="Primary">
      <button
        class="side-brand"
        type="button"
        title="engram — go to digest"
        onClick={() => navigate({ name: "digest" })}
      >
        <img
          class="brand-icon"
          src="/icons/mark-96.png"
          alt=""
          width={22}
          height={22}
        />
        <span>engram</span>
      </button>
      {PRIMARY.map((link) => (
        <NavButton key={link.label} link={link} current={current} />
      ))}
      <div class="side-footer">
        <button
          class="nav"
          type="button"
          onClick={() => {
            toggleTheme();
          }}
        >
          <span class="dot" aria-hidden="true" />
          {theme.value === "dark" ? "Light theme" : "Dark theme"}
        </button>
        {UTILITY.map((link) => (
          <NavButton key={link.label} link={link} current={current} />
        ))}
      </div>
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
        Today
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
        <div class="nav-group-label">App</div>
        {UTILITY.map((link) => (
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
