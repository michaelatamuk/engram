import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type {
  Contradiction,
  Proposal,
} from "../../api/endpoints/curation";
import { pushToast } from "../../store";

function reasonOf(item: Proposal): string {
  return item.evidence
    .filter((value) => !value.endsWith(".md"))
    .join(", ");
}

function summaryOf(item: Proposal): string {
  if (item.kind === "write") {
    return `write ${String(item.payload.path ?? "")}`;
  }
  if (item.kind === "memory") {
    return `remember ${String(item.payload.text ?? "").slice(0, 100)}`;
  }
  if (item.kind === "memory_forget") {
    return `forget ${String(item.payload.key ?? "")}`;
  }
  return JSON.stringify(item.payload);
}

export function ProposalsPanel() {
  const items = useSignal<Proposal[] | null>(null);
  const checks = useSignal<Contradiction[] | null>(null);
  const busy = useSignal("");
  const error = useSignal("");

  const load = async () => {
    try {
      const data = await api.proposals();
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const generate = async () => {
    busy.value = "generate";
    try {
      const result = await api.generate();
      pushToast(
        `${result.merges} merge and ${result.links} link proposals`,
      );
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const accept = async (item: Proposal) => {
    if (
      item.kind === "merge" &&
      !window.confirm("Accept this merge? One note moves to the trash.")
    ) {
      return;
    }
    if (
      item.kind === "write" &&
      !window.confirm(
        `Accept this write? It will create or overwrite ${String(
          item.payload.path ?? "the note",
        )}.`,
      )
    ) {
      return;
    }
    if (
      item.kind === "memory" &&
      !window.confirm("Accept this memory? It writes a note under memory/.")
    ) {
      return;
    }
    if (
      item.kind === "memory_forget" &&
      !window.confirm(
        "Accept this forget request? The fact moves to the trash.",
      )
    ) {
      return;
    }
    busy.value = String(item.id);
    try {
      await api.accept(item.id);
      pushToast(`Accepted ${item.kind}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const reject = async (item: Proposal) => {
    busy.value = String(item.id);
    try {
      await api.reject(item.id);
      pushToast(`Rejected ${item.kind}`);
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const check = async () => {
    busy.value = "contradictions";
    try {
      const data = await api.contradictions();
      checks.value = data.items;
      if (data.items.length === 0) pushToast("No contradictions found");
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Proposals</h2>
      <p class="muted">
        Merge duplicate notes, add missing links, or ask the model to compare
        mentions of one entity.
      </p>
      <div class="toolbar">
        <button
          class="button"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void generate()}
        >
          {busy.value === "generate" ? "Generating…" : "Generate proposals"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void check()}
        >
          {busy.value === "contradictions"
            ? "Checking…"
            : "Check contradictions"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No pending proposals.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.id}>
              <strong>{item.kind}</strong>{" "}
              <span class="muted">
                #{item.id} · {summaryOf(item)}
                {reasonOf(item) ? ` · ${reasonOf(item)}` : ""}
              </span>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void accept(item)}
              >
                Accept
              </button>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void reject(item)}
              >
                Reject
              </button>
            </li>
          ))}
        </ul>
      )}
      {checks.value !== null ? (
        checks.value.length === 0 ? (
          <p class="muted">No contradictions found.</p>
        ) : (
          <ul>
            {checks.value.map((item) => (
              <li key={`${item.entity}-${item.a.path}-${item.b.path}`}>
                <strong>{item.entity}</strong>{" "}
                <span class="muted">{item.a.path}</span> vs{" "}
                <span class="muted">{item.b.path}</span>
              </li>
            ))}
          </ul>
        )
      ) : null}
    </section>
  );
}
