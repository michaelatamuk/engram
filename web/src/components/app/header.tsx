import { api } from "../../api/client";
import { online, pendingCount } from "../../lib/offline";
import { applyPwaUpdate, pwaUpdate } from "../../lib/pwa";
import {
  captureOpen,
  navigate,
  paletteOpen,
  pushToast,
  route,
} from "../../store";

export function TopBar() {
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
          src="/icons/mark-96.png"
          alt=""
          width={24}
          height={24}
        />
      </button>
      {route.value.name === "search" ? null : (
        <button
          class="top-command"
          type="button"
          onClick={() => {
            paletteOpen.value = true;
          }}
        >
          <span>Search</span> <span class="kbd">Ctrl K</span>
        </button>
      )}
      {!online.value ? <span class="chip offline">offline</span> : null}
      {pendingCount.value > 0 ? (
        <span class="chip pending">{pendingCount.value} waiting</span>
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


