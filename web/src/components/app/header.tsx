import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { Stats } from "../../api/types";
import { online, pendingCount } from "../../lib/offline";
import {
  applyPwaUpdate,
  installEvent,
  installed,
  promptInstall,
  pwaUpdate,
} from "../../lib/pwa";
import { captureOpen, dataVersion, navigate, pushToast } from "../../store";

export function TopBar() {
  const query = useSignal("");

  const search = () => {
    const value = query.value.trim();
    if (value) navigate({ name: "search", q: value });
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
      <button
        class="brand-link"
        type="button"
        title="engram — go to digest"
        aria-label="engram — go to digest"
        onClick={() => navigate({ name: "digest" })}
      >
        <img
          class="brand-icon"
          src="/icons/icon-192.png"
          alt=""
          width={24}
          height={24}
        />
      </button>
      <form
        class="top-search"
        onSubmit={(event) => {
          event.preventDefault();
          search();
        }}
      >
        <input
          value={query.value}
          type="search"
          placeholder="Search or jump…"
          aria-label="Search from anywhere"
          onInput={(event) => {
            query.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
      </form>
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
      <button class="button ghost" type="button" onClick={() => void openToday()}>
        Today
      </button>
      <button
        class="button ghost capture-button"
        type="button"
        onClick={() => {
          captureOpen.value = true;
        }}
      >
        Capture <span class="muted">Ctrl+Shift+N</span>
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

export function StatusBar() {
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
