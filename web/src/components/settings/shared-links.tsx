import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { ShareLink } from "../../api/endpoints/shares";
import { pushToast } from "../../store";

export function SharedLinksPanel() {
  const items = useSignal<ShareLink[]>([]);
  const error = useSignal("");
  const busy = useSignal("");
  const loaded = useSignal(false);

  const load = async () => {
    try {
      items.value = (await api.shares()).items;
      loaded.value = true;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const revoke = async (id: string) => {
    if (!window.confirm("Revoke this share link?")) return;
    busy.value = id;
    try {
      await api.revokeShare(id);
      items.value = (await api.shares()).items;
      pushToast("Share link revoked");
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Shared links</h2>
      <p class="muted">
        A share link opens one note as read-only HTML and needs no password.
        Creating a new link for the same note replaces the old one. Revoke a
        link here when it should stop working.
      </p>
      {loaded.value && items.value.length === 0 ? (
        <p class="muted">No shared notes.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.id}>
              <strong>{item.path}</strong>{" "}
              <span class="muted">
                since {item.created.slice(0, 10)} · {item.id.slice(0, 10)}
              </span>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void revoke(item.id)}
              >
                {busy.value === item.id ? "Revoking…" : "Revoke"}
              </button>
            </li>
          ))}
        </ul>
      )}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </section>
  );
}
