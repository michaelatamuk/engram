import { useSettingsActions } from "./actions";
import { useSettingsData } from "./data";
import type { SettingsController } from "./types";

export type { SettingsController, SettingsMode } from "./types";

export function useSettings(): SettingsController {
  const data = useSettingsData();
  const actions = useSettingsActions(data);

  return {
    data: data.data,
    health: data.health,
    pending: data.pending,
    mode: data.mode,
    query: data.query,
    open: data.open,
    error: data.error,
    notice: data.notice,
    saving: data.saving,
    impact: data.impact,
    reveal: data.reveal,
    tested: data.tested,
    confirmingReset: data.confirmingReset,
    restartPending: data.restartPending,
    job: data.job,
    fileInput: data.fileInput,
    usage: data.usage,
    dirtyKeys: data.dirtyKeys,
    save: actions.save,
    discard: actions.discard,
    resetEverything: actions.resetEverything,
    exportFile: actions.exportFile,
    importFile: actions.importFile,
    test: actions.test,
    reindex: actions.reindex,
    showReveal: actions.showReveal,
    setValue: actions.setValue,
    resetControl: actions.resetControl,
  };
}
