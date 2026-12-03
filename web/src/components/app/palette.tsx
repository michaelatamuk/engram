import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { Hit } from "../../api/types";
import { navigate, paletteOpen, helpOpen, pushToast, toggleTheme } from "../../store";
import { captureOpen, recentQueries } from "../../store";

type Item = {
  label: string;
  detail?: string;
  run: () => void;
};

const ACTIONS: Item[] = [
  {
    label: "Quick capture",
    detail: "Ctrl+Shift+N",
    run: () => {
      captureOpen.value = true;
    },
  },
  { label: "Go to digest", run: () => navigate({ name: "digest" }) },
  { label: "Search notes", run: () => navigate({ name: "search", q: "" }) },
  { label: "Open settings", run: () => navigate({ name: "settings" }) },
  { label: "Toggle theme", run: toggleTheme },
  {
    label: "Reindex the vault",
    run: () => {
      api
        .reindex()
        .then(() => pushToast("Reindex started"))
        .catch((cause: unknown) =>
          pushToast(cause instanceof Error ? cause.message : String(cause)),
        );
    },
  },
];

function matches(label: string, query: string): boolean {
  if (!query) return true;
  const haystack = label.toLowerCase();
  const needle = query.toLowerCase().trim();
  let position = 0;
  for (const character of needle) {
    position = haystack.indexOf(character, position);
    if (position === -1) return false;
    position += 1;
  }
  return true;
}

export function Palette() {
  const query = useSignal("");
  const hits = useSignal<Hit[]>([]);
  const index = useSignal(0);
  const input = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const previous = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (paletteOpen.value) {
      previous.current = document.activeElement as HTMLElement | null;
      query.value = "";
      hits.value = [];
      index.value = 0;
      document.body.style.overflow = "hidden";
      window.setTimeout(() => input.current?.focus(), 0);
      return () => {
        document.body.style.overflow = "";
        previous.current?.focus();
      };
    }
    return undefined;
  }, [paletteOpen.value]);

  useEffect(() => {
    const text = query.value.trim();
    if (text.length < 2) {
      hits.value = [];
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(() => {
      api
        .search(text)
        .then((data) => {
          if (!cancelled) {
            hits.value = data.items.slice(0, 5);
            index.value = 0;
          }
        })
        .catch(() => undefined);
    }, 150);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [query.value]);

  if (!paletteOpen.value) {
    return null;
  }

  const actions = ACTIONS.filter((action) => matches(action.label, query.value));
  const recent = query.value
    ? []
    : recentQueries.value.slice(0, 5).map((item) => ({
        label: item,
        detail: "recent search",
        run: () => navigate({ name: "search", q: item }),
      }));
  const items: Item[] = [
    ...actions,
    ...recent,
    ...hits.value.map((hit) => ({
      label: hit.heading || hit.path,
      detail: hit.path,
      run: () => navigate({ name: "note", path: hit.path }),
    })),
  ];

  const close = () => {
    paletteOpen.value = false;
  };

  const runAt = (position: number) => {
    const item = items[position];
    if (!item) return;
    close();
    item.run();
  };

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the overlay is a pointer-only dismiss target; Escape and the palette controls close it.
    <div
      class="overlay"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <div
        class="palette"
        role="dialog"
        aria-modal="true"
        aria-label="Command palette"
        ref={dialog}
        onKeyDown={(event) => {
          if (event.key === "Escape") {
            event.preventDefault();
            close();
          } else if (event.key === "ArrowDown") {
            event.preventDefault();
            index.value = Math.min(index.value + 1, items.length - 1);
          } else if (event.key === "ArrowUp") {
            event.preventDefault();
            index.value = Math.max(index.value - 1, 0);
          } else if (event.key === "Enter") {
            event.preventDefault();
            runAt(index.value);
          } else if (event.key === "Tab") {
            event.preventDefault();
            input.current?.focus();
          }
        }}
      >
        <input
          ref={input}
          value={query.value}
          placeholder="Search or run a command…"
          aria-label="Command palette"
          aria-controls="palette-items"
          aria-activedescendant={
            items.length > 0 ? `palette-option-${index.value}` : undefined
          }
          onInput={(event) => {
            query.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        {/* biome-ignore lint/a11y/noNoninteractiveElementToInteractiveRole: listbox is a composite widget; focus stays in the input and arrow keys move aria-activedescendant. */}
        <ul id="palette-items" role="listbox" aria-label="Commands">
          {items.length === 0 ? (
            <li class="muted" style="padding: 10px 12px">
              Nothing matches.
            </li>
          ) : (
            items.map((item, position) => (
              // biome-ignore lint/a11y/useKeyWithClickEvents: keyboard selection is handled by the palette's onKeyDown.
              <li
                key={`${item.label}-${position}`}
                id={`palette-option-${position}`}
                // biome-ignore lint/a11y/noNoninteractiveElementToInteractiveRole: option is part of the listbox composite widget.
                role="option"
                tabIndex={-1}
                aria-selected={position === index.value}
                class={position === index.value ? "option selected" : "option"}
                onMouseEnter={() => {
                  index.value = position;
                }}
                onClick={() => runAt(position)}
              >
                <span>{item.label}</span>
                {item.detail ? <span class="detail">{item.detail}</span> : null}
              </li>
            ))
          )}
        </ul>
      </div>
    </div>
  );
}

export function Help() {
  if (!helpOpen.value) {
    return null;
  }

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the overlay is a pointer-only dismiss target; Escape and the dialog buttons close it.
    <div
      class="overlay"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) helpOpen.value = false;
      }}
    >
      <div
        class="palette help"
        role="dialog"
        aria-modal="true"
        aria-label="Keyboard shortcuts"
      >
        <h2>Keyboard</h2>
        <dl>
          <dt>Ctrl / Cmd + K</dt>
          <dd>Command palette</dd>
          <dt>/</dt>
          <dd>Jump to search</dd>
          <dt>Ctrl / Cmd + Shift + N</dt>
          <dd>Quick capture (Alt + N also works)</dd>
          <dt>j / k</dt>
          <dd>Move through results</dd>
          <dt>Enter</dt>
          <dd>Open the selected result</dd>
          <dt>?</dt>
          <dd>This list</dd>
          <dt>Esc</dt>
          <dd>Close</dd>
        </dl>
      </div>
    </div>
  );
}
