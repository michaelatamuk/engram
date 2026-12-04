import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { GitStatus } from "../../api/endpoints/git";
import { pushToast } from "../../store";

export function GitPanel() {
  const status = useSignal<GitStatus | null>(null);
  const message = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");

  const load = async () => {
    try {
      status.value = await api.gitStatus();
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const run = async (action: "commit" | "pull" | "push" | "sync") => {
    busy.value = action;
    try {
      if (action === "commit") {
        const result = await api.gitCommit(message.value);
        status.value = result.status;
        pushToast(result.committed ? "Changes committed" : "Nothing to commit");
      } else if (action === "pull") {
        const result = await api.gitPull();
        status.value = result.status;
        pushToast("Pulled");
      } else if (action === "push") {
        const result = await api.gitPush();
        status.value = result.status;
        pushToast("Pushed");
      } else {
        const result = await api.gitSync(message.value);
        status.value = result.status;
        pushToast(result.committed ? "Synced" : "Synced (no changes)");
      }
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const current = status.value;
  return (
    <section class="section">
      <h2>Git sync</h2>
      {current === null ? (
        <p class="muted">Checking…</p>
      ) : !current.enabled ? (
        <p class="muted">
          The vault is not a git repository. Run <code>git init</code> in the
          vault and add a remote, then reopen this panel.
        </p>
      ) : (
        <>
          <p class="muted">
            Branch {current.branch} · remote {current.remote || "none"} ·{" "}
            {current.changed.length} changed · ahead {current.ahead} · behind{" "}
            {current.behind}
          </p>
          {current.changed.length > 0 ? (
            <ul>
              {current.changed.slice(0, 10).map((path) => (
                <li key={path}>
                  <span class="muted">{path}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p class="muted">Working tree clean.</p>
          )}
          <div class="toolbar">
            <input
              value={message.value}
              placeholder="Commit message (optional)"
              aria-label="Commit message"
              onInput={(event) => {
                message.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button
              class="button"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => void run("commit")}
            >
              {busy.value === "commit" ? "Committing…" : "Commit"}
            </button>
            <button
              class="button ghost"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => void run("pull")}
            >
              {busy.value === "pull" ? "Pulling…" : "Pull"}
            </button>
            <button
              class="button ghost"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => void run("push")}
            >
              {busy.value === "push" ? "Pushing…" : "Push"}
            </button>
            <button
              class="button"
              type="button"
              disabled={busy.value !== ""}
              onClick={() => void run("sync")}
            >
              {busy.value === "sync" ? "Syncing…" : "Sync now"}
            </button>
          </div>
          <p class="muted">
            Pull uses <code>--ff-only</code>; a diverged branch stops with a
            message instead of creating a merge commit.
          </p>
        </>
      )}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </section>
  );
}
