import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { SavedSearch } from "../../api/endpoints/search";
import { pushToast } from "../../store";

const FREQUENCIES = ["off", "daily", "weekly"];

export function SavedSearchesPanel() {
  const items = useSignal<SavedSearch[] | null>(null);
  const name = useSignal("");
  const query = useSignal("");
  const frequency = useSignal("daily");
  const busy = useSignal("");
  const error = useSignal("");

  const load = async () => {
    try {
      const data = await api.saved();
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const save = async () => {
    const target = name.value.trim();
    const text = query.value.trim();
    if (!target || !text) {
      error.value = "Name and query are both required.";
      return;
    }
    busy.value = "save";
    try {
      await api.saveSearch(target, text, frequency.value);
      pushToast(`Saved ${target}`);
      name.value = "";
      query.value = "";
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const run = async (target: string) => {
    busy.value = target;
    try {
      const result = await api.research(target, true);
      const written = result.written[0];
      pushToast(
        written
          ? `Research wrote ${written.items} new item${written.items === 1 ? "" : "s"}`
          : "No new results",
      );
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const remove = async (target: string) => {
    busy.value = target;
    try {
      await api.removeSearch(target);
      pushToast(`Removed ${target}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Saved searches</h2>
      <p class="muted">
        Run research to write a review note with only the new matches.
      </p>
      <div class="toolbar">
        <input
          value={name.value}
          placeholder="name"
          aria-label="Saved search name"
          onInput={(event) => {
            name.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <input
          value={query.value}
          placeholder="query, e.g. tag:book status:unread"
          aria-label="Saved search query"
          onInput={(event) => {
            query.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <select
          aria-label="Research frequency"
          value={frequency.value}
          onChange={(event) => {
            frequency.value = (event.currentTarget as HTMLSelectElement).value;
          }}
        >
          {FREQUENCIES.map((value) => (
            <option value={value} key={value}>
              {value}
            </option>
          ))}
        </select>
        <button
          class="button"
          type="button"
          disabled={busy.value === "save"}
          onClick={() => void save()}
        >
          {busy.value === "save" ? "Saving…" : "Save search"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No saved searches yet.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.name}>
              <strong>{item.name}</strong>{" "}
              <span class="muted">
                {item.query} · {item.frequency}
                {item.last_research
                  ? ` · last run ${item.last_research.slice(0, 10)}`
                  : ""}
              </span>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void run(item.name)}
              >
                {busy.value === item.name ? "Running…" : "Run now"}
              </button>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void remove(item.name)}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
