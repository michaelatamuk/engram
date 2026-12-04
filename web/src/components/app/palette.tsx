import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { Highlight, Hit } from "../../api/types";
import { navigate, paletteOpen, recentQueries } from "../../store";
import { ACTIONS, matches, type Item } from "./palette-commands";

export function Palette() {
  const query = useSignal("");
  const hits = useSignal<Hit[]>([]);
  const quotes = useSignal<Highlight[]>([]);
  const index = useSignal(0);
  const input = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDivElement>(null);
  const previous = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (paletteOpen.value) {
      previous.current = document.activeElement as HTMLElement | null;
      query.value = "";
      hits.value = [];
      quotes.value = [];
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
      quotes.value = [];
      return;
    }

    let cancelled = false;
    const timer = window.setTimeout(() => {
      Promise.all([api.search(text), api.highlights(text)])
        .then(([data, found]) => {
          if (!cancelled) {
            hits.value = data.items.slice(0, 5);
            quotes.value = found.items.slice(0, 3);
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
  const searchAll: Item[] = query.value.trim()
    ? [
        {
          label: `See all results for “${query.value.trim()}”`,
          detail: "Search",
          run: () =>
            navigate({ name: "search", q: query.value.trim() }),
        },
      ]
    : [];
  const items: Item[] = [
    ...actions,
    ...recent,
    ...searchAll,
    ...hits.value.map((hit) => ({
      label: hit.heading || hit.path,
      detail: hit.path,
      run: () => navigate({ name: "note", path: hit.path }),
    })),
    ...quotes.value.map((item) => ({
      label: `“${item.quote.slice(0, 80)}”`,
      detail: `Highlight · ${item.path}`,
      run: () => navigate({ name: "reader", path: item.path }),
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
          placeholder="Search everything or run a command…"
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
