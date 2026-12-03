import { useSignal, type Signal } from "@preact/signals";

import { api } from "../../api/client";
import type { Hit } from "../../api/types";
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
  items: Signal<Hit[] | null>,
  state: SearchBulkState,
): SearchBulk {
  const { selecting, chosen, bulkAction, bulkValue, undoToken } = state;

  async function applyBulk() {
    const action = bulkAction.value;
    const paths = chosen.value.slice();
    if (!paths.length) return;

    try {
      const result = await api.bulk(action, paths, bulkValue.value);
      undoToken.value = result.undo;
      chosen.value = [];
      if (action !== "tag") {
        items.value = (items.value ?? []).filter(
          (hit) => !paths.includes(hit.path),
        );
      }
      pushToast(
        `${result.changed} ${result.changed === 1 ? "note" : "notes"} updated`,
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
