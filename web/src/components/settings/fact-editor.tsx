import { useSignal } from "@preact/signals";
import { useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { MemoryItem } from "../../api/endpoints/memory";
import { pushToast } from "../../store";

type TextSignal = { value: string };
type BusySignal = { value: string };

export function FactEditor({
  fact,
  remind,
  expires,
  scope,
  editingKey,
  busy,
  onRemember,
  onCancel,
  onImported,
}: {
  fact: TextSignal;
  remind: TextSignal;
  expires: TextSignal;
  scope: TextSignal;
  editingKey: TextSignal;
  busy: BusySignal;
  onRemember: () => void;
  onCancel: () => void;
  onImported: () => void;
}) {
  const transfer = useSignal("");
  const error = useSignal("");
  const fileInput = useRef<HTMLInputElement>(null);

  const exportFacts = async () => {
    transfer.value = "export";
    try {
      const data = await api.exportFacts();
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `engram-facts-${new Date().toISOString().slice(0, 10)}.json`;
      anchor.click();
      URL.revokeObjectURL(url);
      pushToast(`Exported ${data.facts.length} facts`);
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      transfer.value = "";
    }
  };

  const importFacts = async (file: File) => {
    transfer.value = "import";
    try {
      const parsed = JSON.parse(await file.text()) as {
        facts?: MemoryItem[];
      };
      const facts = parsed.facts ?? (parsed as unknown as MemoryItem[]);
      const result = await api.importFacts(facts);
      pushToast(`Imported ${result.imported} facts`);
      onImported();
      error.value = result.failed ? `${result.failed} facts failed` : "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      transfer.value = "";
      if (fileInput.current) fileInput.current.value = "";
    }
  };

  const disabled = busy.value !== "" || transfer.value !== "";
  return (
    <>
      <div class="toolbar">
        <input
          value={fact.value}
          placeholder="My birthday is July 30"
          aria-label="Fact to remember"
          onInput={(event) => {
            fact.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <input
          value={remind.value}
          placeholder="07-30"
          aria-label="Reminder MM-DD"
          onInput={(event) => {
            remind.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <input
          value={expires.value}
          placeholder="2027-01-01"
          aria-label="Expires YYYY-MM-DD"
          onInput={(event) => {
            expires.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <input
          value={scope.value}
          placeholder="user"
          aria-label="Memory scope"
          onInput={(event) => {
            scope.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="button"
          type="button"
          disabled={disabled || !fact.value.trim()}
          onClick={onRemember}
        >
          {busy.value === "remember"
            ? "Saving…"
            : editingKey.value
              ? "Update"
              : "Remember"}
        </button>
        {editingKey.value ? (
          <button
            class="button ghost"
            type="button"
            disabled={disabled}
            onClick={onCancel}
          >
            Cancel
          </button>
        ) : null}
        <button
          class="button ghost"
          type="button"
          disabled={disabled}
          onClick={() => void exportFacts()}
        >
          {transfer.value === "export" ? "Exporting…" : "Export facts"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={disabled}
          onClick={() => fileInput.current?.click()}
        >
          {transfer.value === "import" ? "Importing…" : "Import facts"}
        </button>
        <input
          ref={fileInput}
          type="file"
          accept="application/json,.json"
          class="visually-hidden"
          aria-label="Import facts file"
          onChange={(event) => {
            const file = (event.currentTarget as HTMLInputElement).files?.[0];
            if (file) void importFacts(file);
          }}
        />
      </div>
      {editingKey.value ? (
        <p class="muted">Editing {editingKey.value}.</p>
      ) : null}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </>
  );
}
