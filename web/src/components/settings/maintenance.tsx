import type { SettingsController } from "../../hooks/settings/use-settings";
import { installEvent, installed, promptInstall } from "../../lib/pwa";

export function SettingsMaintenance({
  controller,
}: {
  controller: SettingsController;
}) {
  const {
    fileInput,
    job,
    exportFile,
    importFile,
    reindex,
    resetEverything,
    confirmingReset,
  } = controller;

  return (
    <section class="section">
      <h2>Files and maintenance</h2>
      <div class="toolbar">
        <button class="button ghost" type="button" onClick={exportFile}>
          Export settings
        </button>
        <a class="button ghost" href="/api/export/vault" download>
          Export vault
        </a>
        <a class="button ghost" href="/api/export/site" download>
          Export site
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
        <button class="button ghost danger" type="button" onClick={resetEverything}>
          {confirmingReset.value
            ? "Yes, reset every setting"
            : "Reset everything"}
        </button>
        <span class="muted">
          Resetting keeps a backup of the previous file.
        </span>
      </div>
    </section>
  );
}
