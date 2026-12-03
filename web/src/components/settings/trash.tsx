import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import { pushToast } from "../../store";

type TrashItem = { name: string; path: string; deleted: string };

export function TrashPanel() {
  const items = useSignal<TrashItem[] | null>(null);
  const error = useSignal("");
  const busy = useSignal("");

  const load = async () => {
    try {
      const data = await api.trash();
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const restore = async (name: string) => {
    busy.value = name;
    try {
      const result = await api.restoreTrash(name);
      pushToast(`Restored ${result.path}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Trash</h2>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">Trash is empty.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.name}>
              {item.path}{" "}
              <span class="muted">{item.deleted.slice(0, 15)}</span>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void restore(item.name)}
              >
                {busy.value === item.name ? "Restoring…" : "Restore"}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
