import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { Entity, MemoryRecord } from "../../api/endpoints/memory";
import { pushToast } from "../../store";
import { PersonalFactsPanel } from "./personal-facts";

export function MemoryPanel() {
  const items = useSignal<Entity[] | null>(null);
  const record = useSignal<MemoryRecord | null>(null);
  const selected = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");

  const load = async () => {
    try {
      const data = await api.entities();
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const inspect = async (name: string) => {
    selected.value = name;
    busy.value = name;
    try {
      record.value = await api.memory(name);
      error.value = "";
    } catch (cause) {
      record.value = null;
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const rebuild = async () => {
    busy.value = "rebuild";
    try {
      const result = await api.rebuild();
      pushToast(`${result.entities} entities, ${result.mentions} mentions`);
      record.value = null;
      selected.value = "";
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Memory</h2>
      <p class="muted">
        Entities the base remembers, their salience, and where they appeared.
      </p>
      <PersonalFactsPanel />
      <h3>Entities</h3>
      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void rebuild()}
        >
          {busy.value === "rebuild" ? "Rebuilding…" : "Rebuild memory"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No entities yet.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.name}>
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void inspect(item.name)}
              >
                {item.name}
              </button>{" "}
              <span class="muted">
                {item.kind} · {item.salience.toFixed(2)}
                {item.pinned ? " · pinned" : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
      {record.value ? (
        <div class="panel">
          <h3>{record.value.name}</h3>
          <p class="muted">
            salience {record.value.salience.toFixed(2)}
            {record.value.pinned ? " · pinned" : ""}
          </p>
          {record.value.mentions.length === 0 ? (
            <p class="muted">No mentions.</p>
          ) : (
            <ul>
              {record.value.mentions.map((mention) => (
                <li key={`${mention.path}-${mention.created}`}>
                  <strong>{mention.path}</strong>{" "}
                  <span class="muted">{mention.created.slice(0, 10)}</span>
                  <p class="muted">{mention.snippet}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
      {selected.value && !record.value && busy.value === "" ? (
        <p class="muted">Nothing remembered about {selected.value}.</p>
      ) : null}
    </section>
  );
}
