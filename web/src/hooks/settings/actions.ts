import { api } from "../../api/client";
import { applyAppearance, bumpData, pushToast } from "../../store";
import type { SettingsActions, SettingsData } from "./types";

export function useSettingsActions(data: SettingsData): SettingsActions {
  const {
    data: settingsData,
    pending,
    error,
    notice,
    saving,
    impact,
    reveal,
    tested,
    confirmingReset,
    restartPending,
    job,
    dirtyKeys,
    load,
  } = data;

  function setValue(key: string, value: unknown) {
    pending.value = { ...pending.value, [key]: value };
    notice.value = "";
    error.value = "";
  }

  async function save() {
    if (!dirtyKeys.length) return;
    saving.value = true;
    error.value = "";
    notice.value = "";
    try {
      const result = await api.saveSettings(pending.value);
      const restart = result.settings
        .filter((item) => item.restart && item.key in result.changes)
        .map((item) => item.label);
      if (settingsData.value)
        settingsData.value = {
          ...settingsData.value,
          settings: result.settings,
        };
      pending.value = {};
      reveal.value = "";

      const themeValue = result.settings.find(
        (item) => item.key === "appearance.theme",
      );
      const sizeValue = result.settings.find(
        (item) => item.key === "appearance.text_size",
      );
      applyAppearance(
        String(themeValue?.value ?? "system"),
        String(sizeValue?.value ?? "medium"),
      );

      restartPending.value = restart;
      notice.value = restart.length
        ? `Saved. Restart engram to apply: ${restart.join(", ")}.`
        : "Saved.";
      await load();
      bumpData();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      saving.value = false;
    }
  }

  function discard() {
    pending.value = {};
    error.value = "";
    notice.value = "";
    impact.value = [];
  }

  async function resetEverything() {
    if (!confirmingReset.value) {
      confirmingReset.value = true;
      return;
    }
    try {
      const result = await api.resetAllSettings();
      confirmingReset.value = false;
      pending.value = {};
      await load();
      pushToast(
        result.backup
          ? "All settings reset; the old file was backed up"
          : "All settings reset",
      );
      applyAppearance("system", "medium");
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  }

  async function exportFile() {
    try {
      const result = await api.exportSettings();
      const blob = new Blob([result.text], { type: "text/plain" });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.file;
      anchor.click();
      URL.revokeObjectURL(url);
      pushToast("Settings exported");
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  }

  async function importFile(file: File) {
    try {
      const text = await file.text();
      const result = await api.importSettings(text);
      pending.value = {};
      await load();
      pushToast(`${Object.keys(result.changes).length} settings imported`);
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  }

  async function test(service: "answers" | "meaning") {
    tested.value = { ...tested.value, [service]: "Testing…" };
    try {
      const result = await api.testConnection(service);
      tested.value = {
        ...tested.value,
        [service]: `${result.ok ? "✓" : "✗"} ${result.message}`,
      };
    } catch (cause) {
      tested.value = {
        ...tested.value,
        [service]: cause instanceof Error ? cause.message : String(cause),
      };
    }
  }

  async function reindex() {
    try {
      const started = await api.reindex();
      job.value = started;
      pushToast("Reindex started");
      for (let attempt = 0; attempt < 240; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        const current = await api.job(started.id);
        job.value = current;
        if (current.status !== "running") {
          await load();
          break;
        }
      }
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  }

  function showReveal(key: string) {
    reveal.value = key;
    window.setTimeout(() => {
      if (reveal.value === key) reveal.value = "";
    }, 10_000);
  }

  function resetControl(key: string, value: unknown) {
    setValue(key, value);
  }

  return {
    save,
    discard,
    resetEverything,
    exportFile,
    importFile,
    test,
    reindex,
    showReveal,
    setValue,
    resetControl,
  };
}
