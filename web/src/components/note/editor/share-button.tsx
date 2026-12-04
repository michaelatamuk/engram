import { useSignal } from "@preact/signals";

import { api } from "../../../api/client";
import { pushToast } from "../../../store";

export function ShareButton({ path }: { path: string }) {
  const busy = useSignal(false);

  const share = async () => {
    busy.value = true;
    try {
      const result = await api.createShare(path);
      const url = `${window.location.origin}/s/${result.token}`;
      try {
        await navigator.clipboard.writeText(url);
        pushToast("Share link copied");
      } catch {
        window.prompt("Share link", url);
      }
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    } finally {
      busy.value = false;
    }
  };

  return (
    <button
      class="button ghost"
      type="button"
      disabled={busy.value}
      onClick={() => void share()}
    >
      {busy.value ? "Sharing…" : "Share"}
    </button>
  );
}
