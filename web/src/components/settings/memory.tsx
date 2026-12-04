import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type {
  Entity,
  Fact,
  MemoryRecord,
  WhyRecord,
} from "../../api/endpoints/memory";
import { pushToast } from "../../store";

export function MemoryPanel() {
  const items = useSignal<Entity[] | null>(null);
  const record = useSignal<MemoryRecord | null>(null);
  const selected = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");
  const fact = useSignal("");
  const remind = useSignal("");
  const expires = useSignal("");
  const recallQuery = useSignal("");
  const recalled = useSignal<Fact[] | null>(null);
  const whyRecord = useSignal<WhyRecord | null>(null);

  const load = async () => {
    try {
      const data = await api.entities();
      items.value = data.items;
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    }
  };

  useEffect(() => {
    void load();
  }, []);

  const remember = async () => {
    const text = fact.value.trim();
    if (!text) return;
    busy.value = "remember";
    try {
      const result = await api.remember(
        text,
        undefined,
        "me",
        remind.value,
        expires.value,
      );
      pushToast(`Remembered ${result.key}`);
      fact.value = "";
      remind.value = "";
      expires.value = "";
      recalled.value = (await api.recall(recallQuery.value)).items;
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
      recalled.value = (await api.recall(recallQuery.value)).items;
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
      recalled.value = (await api.recall(recallQuery.value)).items;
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

  const inspect = async (name: string) => {
    selected.value = name;
    busy.value = name;
    try {
      record.value = await api.memory(name);
      error.value = "";
    } catch (cause) {
      record.value = null;
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const rebuild = async () => {
    busy.value = "rebuild";
    try {
      const result = await api.rebuild();
      pushToast(
        `${result.entities} entities, ${result.mentions} mentions`,
      );
      record.value = null;
      selected.value = "";
      await load();
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Memory</h2>
      <p class="muted">
        Personal facts and entities the base remembers, their salience, and
        where they appeared.
      </p>
      <h3>Personal facts</h3>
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
        <button
          class="button"
          type="button"
          disabled={busy.value !== "" || !fact.value.trim()}
          onClick={() => void remember()}
        >
          {busy.value === "remember" ? "Remembering…" : "Remember"}
        </button>
      </div>
      <div class="toolbar">
        <input
          value={recallQuery.value}
          placeholder="birthday"
          aria-label="Recall facts"
          onInput={(event) => {
            recallQuery.value = (event.currentTarget as HTMLInputElement).value;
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
      </div>
      {recalled.value === null ? null : recalled.value.length === 0 ? (
        <p class="muted">Nothing remembered for that query.</p>
      ) : (
        <ul>
          {recalled.value.map((item) => (
            <li key={item.path}>
              <strong>{item.key}</strong>{" "}
              <span class="muted">
                {item.text} · {item.path}
                {item.remind ? ` · ${item.remind}` : ""}
                {item.expires ? ` · until ${item.expires}` : ""}
              </span>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void explainFact(item.key)}
              >
                Why
              </button>{" "}
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void forgetFact(item.key)}
              >
                Forget
              </button>
            </li>
          ))}
        </ul>
      )}
      {whyRecord.value ? (
        <div class="panel">
          <h3>{whyRecord.value.key}</h3>
          <p class="muted">
            {whyRecord.value.path} · created{" "}
            {whyRecord.value.created.slice(0, 10)} · source{" "}
            {whyRecord.value.source}
            {whyRecord.value.valid_from
              ? ` · valid from ${whyRecord.value.valid_from.slice(0, 10)}`
              : ""}
            {whyRecord.value.expires
              ? ` · expires ${whyRecord.value.expires}`
              : ""}
            {whyRecord.value.supersedes
              ? ` · supersedes ${whyRecord.value.supersedes.slice(0, 12)}`
              : ""}
          </p>
          <p>{whyRecord.value.text}</p>
          <p class="muted">Revisions</p>
          <ul>
            {whyRecord.value.revisions.map((revision) => (
              <li key={revision.sha}>
                <span class="muted">
                  {revision.sha.slice(0, 12)} · {revision.created}
                </span>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
      <h3>Entities</h3>
      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void rebuild()}
        >
          {busy.value === "rebuild" ? "Rebuilding…" : "Rebuild memory"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No entities yet.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={item.name}>
              <button
                class="chip"
                type="button"
                disabled={busy.value !== ""}
                onClick={() => void inspect(item.name)}
              >
                {item.name}
              </button>{" "}
              <span class="muted">
                {item.kind} · {item.salience.toFixed(2)}
                {item.pinned ? " · pinned" : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
      {record.value ? (
        <div class="panel">
          <h3>{record.value.name}</h3>
          <p class="muted">
            salience {record.value.salience.toFixed(2)}
            {record.value.pinned ? " · pinned" : ""}
          </p>
          {record.value.mentions.length === 0 ? (
            <p class="muted">No mentions.</p>
          ) : (
            <ul>
              {record.value.mentions.map((mention) => (
                <li key={`${mention.path}-${mention.created}`}>
                  <strong>{mention.path}</strong>{" "}
                  <span class="muted">{mention.created.slice(0, 10)}</span>
                  <p class="muted">{mention.snippet}</p>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : null}
      {selected.value && !record.value && busy.value === "" ? (
        <p class="muted">Nothing remembered about {selected.value}.</p>
      ) : null}
    </section>
  );
}
