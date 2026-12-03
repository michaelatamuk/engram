import { useSignal } from "@preact/signals";
import { useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { ImportKind } from "../../api/endpoints/imports";
import { pushToast } from "../../store";

export function ImportPanel() {
  const kind = useSignal<ImportKind>("evernote");
  const importInput = useRef<HTMLInputElement>(null);
  const restoreInput = useRef<HTMLInputElement>(null);
  const confirmRestore = useSignal(false);
  const busy = useSignal("");
  const error = useSignal("");
  const notice = useSignal("");

  const importFile = async (file: File) => {
    busy.value = "import";
    error.value = "";
    notice.value = "";
    try {
      const result = await api.importFile(kind.value, file);
      notice.value = `${result.kind}: ${JSON.stringify(result.result)}`;
      pushToast(`Imported ${file.name}`);
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const restoreVault = async (file: File) => {
    busy.value = "restore";
    error.value = "";
    notice.value = "";
    try {
      const result = await api.restoreVault(file);
      notice.value = `restored: ${JSON.stringify(result.result)}`;
      pushToast("Vault restored");
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Import and restore</h2>
      <p class="muted">
        Import an Evernote .enex or a Readwise CSV/JSON. Restoring a vault zip
        replaces the current files, so it asks for confirmation.
      </p>
      <div class="toolbar">
        <select
          aria-label="Import kind"
          value={kind.value}
          onChange={(event) => {
            kind.value = (event.currentTarget as HTMLSelectElement)
              .value as ImportKind;
          }}
        >
          <option value="evernote">Evernote .enex</option>
          <option value="readwise">Readwise CSV/JSON</option>
        </select>
        <button
          class="button"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => importInput.current?.click()}
        >
          {busy.value === "import" ? "Importing…" : "Choose import file"}
        </button>
        <input
          ref={importInput}
          type="file"
          accept=".enex,.csv,.json"
          class="visually-hidden"
          aria-label="Import file"
          onChange={(event) => {
            const file = (event.currentTarget as HTMLInputElement).files?.[0];
            if (file) void importFile(file);
          }}
        />
      </div>
      <div class="toolbar">
        <label>
          <input
            type="checkbox"
            checked={confirmRestore.value}
            onChange={(event) => {
              confirmRestore.value = (
                event.currentTarget as HTMLInputElement
              ).checked;
            }}
          />{" "}
          I understand restore replaces the vault.
        </label>
        <button
          class="button ghost"
          type="button"
          disabled={!confirmRestore.value || busy.value !== ""}
          onClick={() => restoreInput.current?.click()}
        >
          {busy.value === "restore" ? "Restoring…" : "Choose backup zip"}
        </button>
        <input
          ref={restoreInput}
          type="file"
          accept=".zip"
          class="visually-hidden"
          aria-label="Vault backup"
          onChange={(event) => {
            const file = (event.currentTarget as HTMLInputElement).files?.[0];
            if (file) void restoreVault(file);
          }}
        />
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {notice.value ? <p class="muted">{notice.value}</p> : null}
    </section>
  );
}
