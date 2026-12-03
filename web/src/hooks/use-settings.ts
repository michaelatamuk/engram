import { useSignal, type Signal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import type { Health, Job, SettingsResponse } from "../api/types";
import type { UsageSummary } from "../components/settings/section-parts";
import {
  applyAppearance,
  bumpData,
  pushToast,
  settingsDirty,
} from "../store";

export type SettingsMode = "simple" | "advanced";

export type SettingsController = {
  data: Signal<SettingsResponse | null>;
  health: Signal<Health | null>;
  pending: Signal<Record<string, unknown>>;
  mode: Signal<SettingsMode>;
  query: Signal<string>;
  open: Signal<string[]>;
  error: Signal<string>;
  notice: Signal<string>;
  saving: Signal<boolean>;
  impact: Signal<{ key: string; label: string; message: string }[]>;
  reveal: Signal<string>;
  tested: Signal<Record<string, string>>;
  confirmingReset: Signal<boolean>;
  restartPending: Signal<string[]>;
  job: Signal<Job | null>;
  fileInput: { current: HTMLInputElement | null };
  usage: Signal<UsageSummary | null>;
  dirtyKeys: string[];
  save: () => Promise<void>;
  discard: () => void;
  resetEverything: () => Promise<void>;
  exportFile: () => Promise<void>;
  importFile: (file: File) => Promise<void>;
  test: (service: "answers" | "meaning") => Promise<void>;
  reindex: () => Promise<void>;
  showReveal: (key: string) => void;
  setValue: (key: string, value: unknown) => void;
  resetControl: (key: string, value: unknown) => void;
};

export function useSettings(): SettingsController {
  const data = useSignal<SettingsResponse | null>(null);
  const health = useSignal<Health | null>(null);
  const pending = useSignal<Record<string, unknown>>({});
  const mode = useSignal<SettingsMode>("simple");
  const query = useSignal("");
  const open = useSignal<string[]>(["Appearance", "Search", "Answers"]);
  const error = useSignal("");
  const notice = useSignal("");
  const saving = useSignal(false);
  const impact = useSignal<{ key: string; label: string; message: string }[]>(
    [],
  );
  const reveal = useSignal("");
  const tested = useSignal<Record<string, string>>({});
  const confirmingReset = useSignal(false);
  const restartPending = useSignal<string[]>([]);
  const job = useSignal<Job | null>(null);
  const fileInput = useRef<HTMLInputElement | null>(null);
  const usage = useSignal<UsageSummary | null>(null);

  const load = async () => {
    const [settings, stats, spend] = await Promise.all([
      api.settings(),
      api.health(),
      api.usage(),
    ]);
    data.value = settings;
    health.value = stats;
    usage.value = spend;
  };

  useEffect(() => {
    load().catch((cause: unknown) => {
      error.value = cause instanceof Error ? cause.message : String(cause);
    });
  }, []);

  useEffect(() => {
    settingsDirty.value = Object.keys(pending.value).length > 0;
  }, [pending.value]);

  useEffect(
    () => () => {
      settingsDirty.value = false;
    },
    [],
  );

  useEffect(() => {
    const guard = (event: BeforeUnloadEvent) => {
      if (!Object.keys(pending.value).length) return;
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", guard);
    return () => window.removeEventListener("beforeunload", guard);
  }, []);

  const dirtyKeys = Object.keys(pending.value);

  useEffect(() => {
    if (dirtyKeys.length === 0) {
      impact.value = [];
      return;
    }
    let cancelled = false;
    api
      .settingsImpact(dirtyKeys)
      .then((result) => {
        if (!cancelled) impact.value = result.items;
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [dirtyKeys.join(",")]);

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
      if (data.value) data.value = { ...data.value, settings: result.settings };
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
    data,
    health,
    pending,
    mode,
    query,
    open,
    error,
    notice,
    saving,
    impact,
    reveal,
    tested,
    confirmingReset,
    restartPending,
    job,
    fileInput,
    usage,
    dirtyKeys,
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
