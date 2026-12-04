import { useSignal } from "@preact/signals";

import { api } from "../../api/client";
import type { Fact, WhyRecord } from "../../api/endpoints/memory";
import { pushToast } from "../../store";

export function PersonalFactsPanel() {
  const fact = useSignal("");
  const remind = useSignal("");
  const expires = useSignal("");
  const scope = useSignal("user");
  const recallQuery = useSignal("");
  const recallScope = useSignal("");
  const recalled = useSignal<Fact[] | null>(null);
  const stale = useSignal<Fact[] | null>(null);
  const whyRecord = useSignal<WhyRecord | null>(null);
  const busy = useSignal("");
  const error = useSignal("");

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
        scope.value,
      );
      pushToast(`Remembered ${result.key}`);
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
      </div>
      {recalled.value === null ? null : recalled.value.length === 0 ? (
        <p class="muted">Nothing remembered for that query.</p>
      ) : (
        <ul>
          {recalled.value.map((item) => (
            <li key={item.path}>
              <strong>{item.key}</strong>{" "}
              <span class="muted">
                {item.text} · {item.path} · {item.scope}
                {item.remind ? ` · ${item.remind}` : ""}
                {item.expires ? ` · until ${item.expires}` : ""}
                {item.confirmed
                  ? ` · strength ${item.strength.toFixed(2)}`
                  : ""}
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
      {stale.value === null ? null : stale.value.length === 0 ? (
        <p class="muted">Nothing needs a review.</p>
      ) : (
        <div class="panel">
          <h4>Facts to review</h4>
          <ul>
            {stale.value.map((item) => (
              <li key={item.path}>
                <strong>{item.key}</strong>{" "}
                <span class="muted">
                  {item.text} · confirmed {item.confirmed || "never"} · strength{" "}
                  {item.strength.toFixed(2)}
                </span>{" "}
                <button
                  class="chip"
                  type="button"
                  disabled={busy.value !== ""}
                  onClick={() => void confirmFact(item.key)}
                >
                  Confirm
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
        </div>
      )}
      {whyRecord.value ? (
        <div class="panel">
          <h3>{whyRecord.value.key}</h3>
          <p class="muted">
            {whyRecord.value.path} · {whyRecord.value.scope} · created{" "}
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
          {whyRecord.value.forgotten ? (
            <p class="muted">
              Forgotten{whyRecord.value.reason ? `: ${whyRecord.value.reason}` : ""}
            </p>
          ) : (
            <p>{whyRecord.value.text}</p>
          )}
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
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </div>
  );
}
