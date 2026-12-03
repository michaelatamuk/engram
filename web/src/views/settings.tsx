import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Stats } from "../api/types";
import { pushToast, theme, toggleTheme } from "../store";

export function SettingsView() {
  const stats = useSignal<Stats | null>(null);
  const busy = useSignal(false);

  useEffect(() => {
    api
      .stats()
      .then((data) => {
        stats.value = data;
      })
      .catch(() => undefined);
  }, []);

  async function reindex() {
    busy.value = true;
    try {
      const job = await api.reindex();
      pushToast("Reindex started");

      for (let attempt = 0; attempt < 120; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        const current = await api.job(job.id);
        if (current.status !== "running") {
          pushToast(
            current.status === "done"
              ? `Reindexed: ${current.counters?.chunks ?? 0} passages`
              : `Reindex failed: ${current.error ?? "unknown"}`,
          );
          break;
        }
      }
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    } finally {
      busy.value = false;
    }
  }

  return (
    <div>
      <h1>Settings</h1>

      <section class="section">
        <h2>Appearance</h2>
        <button class="button ghost" type="button" onClick={toggleTheme}>
          Switch to {theme.value === "dark" ? "light" : "dark"} theme
        </button>
      </section>

      <section class="section">
        <h2>Index</h2>
        {stats.value ? (
          <ul>
            <li>{stats.value.files} files</li>
            <li>{stats.value.chunks} passages</li>
            <li class="muted">{stats.value.embedder}</li>
            <li class="muted">{stats.value.vault}</li>
          </ul>
        ) : (
          <p class="muted">Loading…</p>
        )}
        <button class="button" type="button" onClick={reindex} disabled={busy.value}>
          {busy.value ? "Reindexing…" : "Reindex now"}
        </button>
      </section>
    </div>
  );
}
