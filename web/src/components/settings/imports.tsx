import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { ImportKind } from "../../api/endpoints/imports";
import { pushToast } from "../../store";

export function ImportPanel() {
  const kind = useSignal<ImportKind>("evernote");
  const target = useSignal("imported");
  const importInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);
  const restoreInput = useRef<HTMLInputElement>(null);
  const confirmRestore = useSignal(false);
  const restorePassword = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");
  const notice = useSignal("");

  useEffect(() => {
    if (!folderInput.current) return;
    (
      folderInput.current as HTMLInputElement & { webkitdirectory: boolean }
    ).webkitdirectory = true;
  }, []);

  const summary = (result: Record<string, number>) =>
    Object.entries(result)
      .map(([key, value]) => `${value} ${key}`)
      .join(", ");

  const importFile = async (file: File) => {
    busy.value = "import";
    error.value = "";
    notice.value = "";
    try {
      const result = await api.importFile(kind.value, file);
      const detail = summary(result.result);
      notice.value = `Imported ${file.name}${detail ? ` · ${detail}` : ""}`;
      pushToast(`Imported ${file.name}`);
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const importFolder = async (files: FileList) => {
    busy.value = "folder";
    error.value = "";
    notice.value = "";
    try {
      const result = await api.importFolder(
        Array.from(files),
        target.value.trim() || "imported",
      );
      const detail = summary(result.result);
      notice.value = `Imported folder${detail ? ` · ${detail}` : ""}`;
      pushToast("Folder imported");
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
      const result = await api.restoreVault(file, restorePassword.value);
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
        Import an Evernote .enex, a Readwise CSV/JSON, a Roam JSON export or an
        Apple Notes/HTML file or zip. Restoring a vault zip replaces the
        current files, so it asks for confirmation.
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
          <option value="roam">Roam JSON</option>
          <option value="apple">Apple Notes / HTML</option>
          <option value="epub">EPUB book</option>
          <option value="transcript">Transcript .vtt/.srt</option>
          <option value="csv">CSV table</option>
          <option value="code">Code / text file</option>
          <option value="bookmarks">Browser bookmarks .html</option>
          <option value="feeds">Feeds .opml</option>
          <option value="rss">RSS / Atom .xml</option>
          <option value="chat">Chat export .txt/.json</option>
          <option value="image">Image or screenshot</option>
          <option value="email">Email .eml</option>
          <option value="mbox">Email thread .mbox</option>
          <option value="history">Browser history .sqlite</option>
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
          accept=".enex,.csv,.json,.html,.htm,.zip,.epub,.vtt,.srt,.txt,.md,.py,.ts,.tsx,.js,.go,.rs,.java,.c,.cpp,.h,.opml,.xml,.rss,.atom,.eml,.mbox,.sqlite,.db,.png,.jpg,.jpeg,.webp,.gif"
          class="visually-hidden"
          aria-label="Import file"
          onChange={(event) => {
            const file = (event.currentTarget as HTMLInputElement).files?.[0];
            if (file) void importFile(file);
          }}
        />
      </div>
      <div class="toolbar">
        <input
          value={target.value}
          placeholder="target folder, e.g. imported/notion"
          aria-label="Import target folder"
          onInput={(event) => {
            target.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => folderInput.current?.click()}
        >
          {busy.value === "folder" ? "Importing…" : "Choose markdown folder"}
        </button>
        <input
          ref={folderInput}
          type="file"
          multiple
          class="visually-hidden"
          aria-label="Markdown folder"
          onChange={(event) => {
            const files = (event.currentTarget as HTMLInputElement).files;
            if (files?.length) void importFolder(files);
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
        <input
          type="password"
          value={restorePassword.value}
          placeholder="Backup password (if encrypted)"
          aria-label="Backup password"
          onInput={(event) => {
            restorePassword.value = (
              event.currentTarget as HTMLInputElement
            ).value;
          }}
        />
        <button
          class="button ghost"
          type="button"
          disabled={!confirmRestore.value || busy.value !== ""}
          onClick={() => restoreInput.current?.click()}
        >
          {busy.value === "restore" ? "Restoring…" : "Choose backup"}
        </button>
        <input
          ref={restoreInput}
          type="file"
          accept=".zip,.enc"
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
