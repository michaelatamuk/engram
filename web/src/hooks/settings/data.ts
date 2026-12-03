import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { Health, Job, SettingsResponse } from "../../api/types";
import type { UsageSummary } from "../../components/settings/section-parts";
import { settingsDirty } from "../../store";
import type {
  SettingsData,
  SettingsImpactItem,
  SettingsMode,
  SettingsTestResults,
} from "./types";

export function useSettingsData(): SettingsData {
  const data = useSignal<SettingsResponse | null>(null);
  const health = useSignal<Health | null>(null);
  const pending = useSignal<Record<string, unknown>>({});
  const mode = useSignal<SettingsMode>("simple");
  const query = useSignal("");
  const open = useSignal<string[]>(["Appearance", "Search", "Answers"]);
  const error = useSignal("");
  const notice = useSignal("");
  const saving = useSignal(false);
  const impact = useSignal<SettingsImpactItem[]>([]);
  const reveal = useSignal("");
  const tested = useSignal<SettingsTestResults>({});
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
    load,
  };
}
