import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import { online, pendingCount } from "../../lib/offline";
import { applyPwaUpdate, pwaUpdate } from "../../lib/pwa";
import {
  captureOpen,
  navigate,
  pushToast,
  route,
  searchFocus,
} from "../../store";

export function TopBar() {
  const value = useSignal("");
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (route.value.name === "search") value.value = route.value.q;
  }, [route.value]);

  useEffect(() => {
    if (!searchFocus.value) return;
    input.current?.focus();
    input.current?.select();
  }, [searchFocus.value]);

  const submit = () => {
    navigate({ name: "search", q: value.value.trim() });
  };

  const openToday = async () => {
    try {
      const result = await api.daily();
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  return (
    <header class="top">
      <div class="top-search">
        <input
          ref={input}
          type="search"
          value={value.value}
          aria-label="Search engram"
          placeholder="Search notes, highlights, tags…"
          onInput={(event) => {
            value.value = (event.currentTarget as HTMLInputElement).value;
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              submit();
            } else if (event.key === "Escape") {
              value.value = "";
              input.current?.blur();
            }
          }}
        />
        <span class="kbd" aria-hidden="true">
          /
        </span>
      </div>
      {!online.value ? <span class="chip offline">offline</span> : null}
      {pendingCount.value > 0 ? (
        <span class="chip pending">{pendingCount.value} waiting</span>
      ) : null}
      <button
        class="button ghost"
        type="button"
        title="Open the daily note"
        onClick={() => void openToday()}
      >
        Daily note
      </button>
      <button
        class="button ghost capture-button"
        type="button"
        title="Quick capture (Ctrl+Shift+N)"
        onClick={() => {
          captureOpen.value = true;
        }}
      >
        + Capture
      </button>
    </header>
  );
}

export function PwaUpdate() {
  if (!pwaUpdate.value) return null;

  return (
    <div class="pwa-update panel" role="status">
      <span>A new version of engram is ready.</span>
      <button class="button" type="button" onClick={applyPwaUpdate}>
        Reload
      </button>
    </div>
  );
}
