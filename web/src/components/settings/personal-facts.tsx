import { useSignal } from "@preact/signals";

import { api } from "../../api/client";
import type {
  DuplicatePair,
  Fact,
  WhyRecord,
} from "../../api/endpoints/memory";
import { pushToast } from "../../store";
import { FactEditor } from "./fact-editor";
import {
  DuplicateFacts,
  FactList,
  StaleFacts,
  WhyPanel,
} from "./fact-panels";

export function PersonalFactsPanel() {
  const fact = useSignal("");
  const remind = useSignal("");
  const expires = useSignal("");
  const scope = useSignal("user");
  const recallQuery = useSignal("");
  const recallScope = useSignal("");
  const recalled = useSignal<Fact[] | null>(null);
  const stale = useSignal<Fact[] | null>(null);
  const duplicates = useSignal<DuplicatePair[] | null>(null);
  const whyRecord = useSignal<WhyRecord | null>(null);
  const editingKey = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");

  const remember = async () => {
    const text = fact.value.trim();
    if (!text) return;
    busy.value = "remember";
    try {
      const editing = editingKey.value;
      const result = await api.remember(
        text,
        editing || undefined,
        "me",
        remind.value,
        expires.value,
        scope.value,
      );
      pushToast(editing ? `Updated ${result.key}` : `Remembered ${result.key}`);
      editingKey.value = "";
      fact.value = "";
      remind.value = "";
      expires.value = "";
      recalled.value = (
        await api.recall(recallQuery.value, 10, recallScope.value)
      ).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const recall = async () => {
    busy.value = "recall";
    try {
      recalled.value = (
        await api.recall(recallQuery.value, 10, recallScope.value)
      ).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const editFact = async (item: Fact) => {
    busy.value = `edit:${item.key}`;
    try {
      const exported = await api.exportFacts();
      const full =
        exported.facts.find((fact) => fact.key === item.key) ?? item;
      fact.value = full.text;
      remind.value = full.remind;
      expires.value = full.expires;
      scope.value = full.scope;
      editingKey.value = item.key;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const cancelEdit = () => {
    editingKey.value = "";
    fact.value = "";
    remind.value = "";
    expires.value = "";
  };

  const refreshFacts = async () => {
    if (recalled.value !== null) {
      recalled.value = (
        await api.recall(recallQuery.value, 10, recallScope.value)
      ).items;
    }
    if (stale.value !== null) {
      stale.value = (await api.stale()).items;
    }
  };

  const reviewStale = async () => {
    busy.value = "stale";
    try {
      stale.value = (await api.stale()).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const findDuplicates = async () => {
    busy.value = "duplicates";
    try {
      duplicates.value = (await api.duplicates()).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const mergeFact = async (keep: string, drop: string) => {
    if (!window.confirm(`Merge ${drop} into ${keep}? ${drop} is forgotten.`)) {
      return;
    }
    busy.value = `merge:${drop}`;
    try {
      await api.merge(keep, drop);
      pushToast(`Merged ${drop} into ${keep}`);
      duplicates.value = (await api.duplicates()).items;
      stale.value = (await api.stale()).items;
      if (recalled.value !== null) {
        recalled.value = (
          await api.recall(recallQuery.value, 10, recallScope.value)
        ).items;
      }
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const confirmFact = async (key: string) => {
    busy.value = `confirm:${key}`;
    try {
      await api.confirm(key);
      pushToast(`Confirmed ${key}`);
      stale.value = (await api.stale()).items;
      if (recalled.value !== null) {
        recalled.value = (
          await api.recall(recallQuery.value, 10, recallScope.value)
        ).items;
      }
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const forgetFact = async (key: string) => {
    if (!window.confirm(`Forget ${key}? The note moves to the trash.`)) {
      return;
    }
    busy.value = `forget:${key}`;
    try {
      await api.forget(key);
      pushToast(`Forgot ${key}`);
      whyRecord.value = null;
      recalled.value = (
        await api.recall(recallQuery.value, 10, recallScope.value)
      ).items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const explainFact = async (key: string) => {
    busy.value = `why:${key}`;
    try {
      whyRecord.value = await api.why(key);
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <div>
      <h3>Personal facts</h3>
      <FactEditor
        fact={fact}
        remind={remind}
        expires={expires}
        scope={scope}
        editingKey={editingKey}
        busy={busy}
        onRemember={() => void remember()}
        onCancel={cancelEdit}
        onImported={() => void refreshFacts()}
      />
      <div class="toolbar">
        <input
          value={recallQuery.value}
          placeholder="birthday"
          aria-label="Recall facts"
          onInput={(event) => {
            recallQuery.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <input
          value={recallScope.value}
          placeholder="scope (optional)"
          aria-label="Recall scope"
          onInput={(event) => {
            recallScope.value = (event.currentTarget as HTMLInputElement).value;
          }}
        />
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void recall()}
        >
          {busy.value === "recall" ? "Recalling…" : "Recall"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void reviewStale()}
        >
          {busy.value === "stale" ? "Loading…" : "Review stale"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void findDuplicates()}
        >
          {busy.value === "duplicates" ? "Checking…" : "Find duplicates"}
        </button>
      </div>
      <FactList
        items={recalled.value}
        busy={busy}
        onEdit={(item) => void editFact(item)}
        onWhy={(key) => void explainFact(key)}
        onForget={(key) => void forgetFact(key)}
      />
      <StaleFacts
        items={stale.value}
        busy={busy}
        onEdit={(item) => void editFact(item)}
        onConfirm={(key) => void confirmFact(key)}
        onForget={(key) => void forgetFact(key)}
      />
      <DuplicateFacts
        items={duplicates.value}
        busy={busy}
        onMerge={(keep, drop) => void mergeFact(keep, drop)}
      />
      <WhyPanel record={whyRecord.value} />
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </div>
  );
}
