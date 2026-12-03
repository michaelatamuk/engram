import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../api/client";
import type { Health, Job, SettingItem, SettingsResponse } from "../api/types";
import { SettingControl } from "../components/setting-control";
import {
  HealthSection,
  SettingsGroup,
  UsageSection,
  type UsageSummary,
} from "../components/settings-section";
import { SIMPLE } from "../components/settings-helpers";
import { installEvent, installed, promptInstall } from "../lib/pwa";
import {
  applyAppearance,
  bumpData,
  pushToast,
  settingsDirty,
} from "../store";

export function SettingsView() {
  const data = useSignal<SettingsResponse | null>(null);
  const health = useSignal<Health | null>(null);
  const pending = useSignal<Record<string, unknown>>({});
  const mode = useSignal<"simple" | "advanced">("simple");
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

  function currentValue(item: SettingItem): unknown {
    return item.key in pending.value ? pending.value[item.key] : item.value;
  }

  function setValue(item: SettingItem, value: unknown) {
    pending.value = { ...pending.value, [item.key]: value };
    notice.value = "";
    error.value = "";
  }

  function resetControl(item: SettingItem) {
    setValue(item, item.default);
  }

  function changed(item: SettingItem): boolean {
    return item.key in pending.value;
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

  if (!data.value) {
    return error.value ? (
      <div class="panel">
        <h2>Could not load settings</h2>
        <p class="muted">{error.value}</p>
      </div>
    ) : (
      <>
        <div class="skeleton" />
        <div class="skeleton" />
      </>
    );
  }

  const items = data.value.settings;
  const byKey = new Map(items.map((item) => [item.key, item]));
  const needle = query.value.trim().toLowerCase();

  const matches = (item: SettingItem) =>
    !needle ||
    `${item.label} ${item.help} ${item.key} ${item.group}`
      .toLowerCase()
      .includes(needle);

  const simpleItems = SIMPLE.map((key) => byKey.get(key)).filter(
    (item): item is SettingItem => Boolean(item),
  );

  const groups = data.value.groups.map((group) => ({
    group,
    entries: items.filter((item) => item.group === group && matches(item)),
  }));

  function renderControl(item: SettingItem) {
    const value = currentValue(item);
    return (
      <SettingControl
        key={item.key}
        item={item}
        value={value}
        changed={changed(item)}
        secretValue={item.key in pending.value ? String(value ?? "") : ""}
        reveal={reveal.value === item.key}
        onValue={(next) => setValue(item, next)}
        onReset={() => resetControl(item)}
        onReveal={() => showReveal(item.key)}
      />
    );
  }

  const changedRestart = dirtyKeys
    .map((key) => byKey.get(key))
    .filter((item): item is SettingItem => Boolean(item?.restart));

  return (
    <div class="settings-page">
      <div class="settings-head">
        <h1>Settings</h1>
        <div class="segmented" role="tablist" aria-label="Settings depth">
          <button
            type="button"
            role="tab"
            aria-selected={mode.value === "simple"}
            class={mode.value === "simple" ? "on" : ""}
            onClick={() => {
              mode.value = "simple";
            }}
          >
            Simple
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode.value === "advanced"}
            class={mode.value === "advanced" ? "on" : ""}
            onClick={() => {
              mode.value = "advanced";
            }}
          >
            Advanced
          </button>
        </div>
      </div>

      {restartPending.value.length > 0 ? (
        <div class="panel warning" role="status">
          Restart engram to apply: {restartPending.value.join(", ")}.
        </div>
      ) : null}

      {health.value ? <HealthSection health={health.value} /> : null}

      {mode.value === "advanced" ? (
        <div class="toolbar">
          <input
            value={query.value}
            placeholder="Search settings…"
            aria-label="Search settings"
            onInput={(event) => {
              query.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
        </div>
      ) : null}

      {mode.value === "simple" ? (
        <section class="section">
          <h2>The everyday choices</h2>
          {simpleItems.filter(matches).map(renderControl)}
        </section>
      ) : (
        groups.map(({ group, entries }) =>
          entries.length === 0 ? null : (
            <SettingsGroup
              key={group}
              group={group}
              entries={entries}
              open={open.value.includes(group)}
              searching={Boolean(needle)}
              testState={
                tested.value[group === "Answers" ? "answers" : "meaning"] ?? ""
              }
              onToggle={() => {
                open.value = open.value.includes(group)
                  ? open.value.filter((item) => item !== group)
                  : [...open.value, group];
              }}
              onTest={() => test(group === "Answers" ? "answers" : "meaning")}
              renderControl={renderControl}
            />
          ),
        )
      )}

      <UsageSection usage={usage.value} />

      <section class="section">
        <h2>Files and maintenance</h2>
        <div class="toolbar">
          <button class="button ghost" type="button" onClick={exportFile}>
            Export settings
          </button>
          <a class="button ghost" href="/api/export/vault" download>
            Export vault
          </a>
          <button
            class="button ghost"
            type="button"
            onClick={() => fileInput.current?.click()}
          >
            Import settings
          </button>
          <input
            ref={fileInput}
            type="file"
            accept=".toml,text/plain"
            class="visually-hidden"
            aria-label="Import settings file"
            onChange={(event) => {
              const file = (event.currentTarget as HTMLInputElement).files?.[0];
              if (file) void importFile(file);
            }}
          />
          <button class="button" type="button" onClick={reindex}>
            {job.value?.status === "running" ? "Reindexing…" : "Reindex now"}
          </button>
          {job.value ? (
            <span class="muted">
              {job.value.status} · {job.value.counters?.chunks ?? 0} passages
            </span>
          ) : null}
          {installed.value ? (
            <span class="muted">Installed as an app.</span>
          ) : installEvent.value ? (
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                void promptInstall().then((outcome) => {
                  if (outcome === "accepted") installed.value = true;
                });
              }}
            >
              Install engram
            </button>
          ) : null}
        </div>
        <div class="toolbar">
          <button
            class="button ghost danger"
            type="button"
            onClick={resetEverything}
          >
            {confirmingReset.value
              ? "Yes, reset every setting"
              : "Reset everything"}
          </button>
          <span class="muted">
            Resetting keeps a backup of the previous file.
          </span>
        </div>
      </section>

      {error.value ? (
        <div class="panel warning" role="alert">
          {error.value}
        </div>
      ) : null}
      {notice.value ? (
        <p class="muted" role="status">
          {notice.value}
        </p>
      ) : null}

      {impact.value.length > 0 ? (
        <div class="panel impact" role="status">
          <h2>Before you save</h2>
          <ul>
            {impact.value.map((item) => (
              <li key={item.key}>
                <strong>{item.label}:</strong> {item.message}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {dirtyKeys.length > 0 ? (
        <div class="settings-bar" role="status" aria-live="polite">
          <span>
            {dirtyKeys.length} unsaved{" "}
            {dirtyKeys.length === 1 ? "change" : "changes"}
          </span>
          {changedRestart.length > 0 ? (
            <span class="muted">Restart needed for some changes.</span>
          ) : null}
          <button class="button ghost" type="button" onClick={discard}>
            Discard
          </button>
          <button
            class="button"
            type="button"
            onClick={save}
            disabled={saving.value}
          >
            {saving.value ? "Saving…" : "Save"}
          </button>
        </div>
      ) : null}
    </div>
  );
}
