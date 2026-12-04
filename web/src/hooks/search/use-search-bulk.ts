import { useSignal } from "@preact/signals";

import { api } from "../../api/client";
import { pushToast } from "../../store";
import type { SearchBulk, SearchBulkState } from "./types";

export function useSearchBulkState(): SearchBulkState {
  const selecting = useSignal(false);
  const chosen = useSignal<string[]>([]);
  const bulkAction = useSignal<"tag" | "move" | "delete">("tag");
  const bulkValue = useSignal("");
  const undoToken = useSignal("");

  return { selecting, chosen, bulkAction, bulkValue, undoToken };
}

export function useSearchBulk(
  state: SearchBulkState,
  refresh: () => void,
): SearchBulk {
  const { selecting, chosen, bulkAction, bulkValue, undoToken } = state;

  async function applyBulk() {
    const action = bulkAction.value;
    const paths = chosen.value.slice();
    if (!paths.length) return;

    try {
      const value = bulkValue.value.trim();
      const result = await api.bulk(action, paths, value);
      undoToken.value = result.undo;
      chosen.value = [];
      refresh();
      const count = `${result.changed} ${
        result.changed === 1 ? "note" : "notes"
      }`;
      pushToast(
        action === "move"
          ? `Moved ${count} to ${value}/ — Undo in Result tools`
          : action === "delete"
            ? `Moved ${count} to trash — Undo in Result tools`
            : `Tagged ${count} with ${value} — Undo in Result tools`,
      );
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  }

  async function undoBulk() {
    if (!undoToken.value) return;
    try {
      await api.undo(undoToken.value);
      undoToken.value = "";
      pushToast("Restored the previous state");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  }

  return {
    selecting,
    chosen,
    bulkAction,
    bulkValue,
    undoToken,
    applyBulk,
    undoBulk,
  };
}
