import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { AgentToken } from "../../api/endpoints/agents";
import { pushToast } from "../../store";

export function AgentTokensPanel() {
  const items = useSignal<AgentToken[] | null>(null);
  const name = useSignal("");
  const scopes = useSignal("read,propose");
  const factScopes = useSignal("user");
  const created = useSignal<{ name: string; token: string } | null>(null);
  const busy = useSignal("");
  const error = useSignal("");

  const load = async () => {
    try {
      items.value = (await api.tokens()).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const create = async () => {
    const label = name.value.trim();
    if (!label) return;
    busy.value = "create";
    try {
      const result = await api.createToken(
        label,
        scopes.value,
        factScopes.value,
      );
      created.value = { name: result.name, token: result.token };
      name.value = "";
      pushToast(`Created token ${result.name}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const revoke = async (label: string) => {
    if (!window.confirm(`Revoke ${label}? The agent loses access.`)) {
      return;
    }
    busy.value = `revoke:${label}`;
    try {
      await api.revokeToken(label);
      pushToast(`Revoked ${label}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Agent tokens</h2>
      <p class="muted">
        One token per agent. The raw token is shown once; only its hash is
        stored. Read tokens can search, read and recall; propose tokens can also
        queue note and memory changes for approval.
      </p>
      <div class="toolbar">
        <input
          value={name.value}
          placeholder="laptop-agent"
          aria-label="Agent token name"
          onInput={(event) => {
            name.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <select
          aria-label="Agent token scopes"
          value={scopes.value}
          onChange={(event) => {
            scopes.value = (event.currentTarget as HTMLSelectElement).value;
          }}
        >
          <option value="read">read</option>
          <option value="read,propose">read,propose</option>
        </select>
        <input
          value={factScopes.value}
          placeholder="user"
          aria-label="Agent fact scopes"
          onInput={(event) => {
            factScopes.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="button"
          type="button"
          disabled={busy.value !== "" || !name.value.trim()}
          onClick={() => void create()}
        >
          {busy.value === "create" ? "Creating…" : "Create token"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {created.value ? (
        <div class="panel">
          <p class="muted">
            Token for {created.value.name} — copy it now, it will not be shown
            again.
          </p>
          <code>{created.value.token}</code>{" "}
          <button
            class="chip"
            type="button"
            onClick={() => {
              void navigator.clipboard.writeText(created.value?.token ?? "");
              pushToast("Copied");
            }}
          >
            Copy
          </button>
        </div>
      ) : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No agent tokens yet.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.name}>
              <strong>{item.name}</strong>{" "}
              <span class="muted">
                {item.scopes.join(",")} · facts{" "}
                {item.fact_scopes.join(",")} ·{" "}
                {item.revoked ? "revoked" : "active"} · {item.calls_today}{" "}
                today
                {item.last_used
                  ? ` · used ${item.last_used.slice(0, 19).replace("T", " ")}`
                  : " · never used"}
              </span>{" "}
              {item.revoked ? null : (
                <button
                  class="chip"
                  type="button"
                  disabled={busy.value !== ""}
                  onClick={() => void revoke(item.name)}
                >
                  Revoke
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
