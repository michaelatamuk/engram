import { api } from "../../api/client";
import type { SettingsController } from "../../hooks/settings/use-settings";
import { installEvent, installed, promptInstall } from "../../lib/pwa";
import { pushToast } from "../../store";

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

  const encryptedBackup = async () => {
    const password = window.prompt("Backup password");
    if (!password) return;
    try {
      const result = await api.encryptedBackup(password);
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      URL.revokeObjectURL(url);
      pushToast("Encrypted backup downloaded");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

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
          onClick={() => void encryptedBackup()}
        >
          Encrypted backup
        </button>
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
