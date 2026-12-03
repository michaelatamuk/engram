import type { ComponentChild } from "preact";

import type { Health, SettingItem } from "../../api/types";

export type UsageSummary = {
  items: {
    day: string;
    purpose: string;
    model: string;
    calls: number;
    prompt_tokens: number;
    completion_tokens: number;
  }[];
  totals: {
    calls: number;
    prompt_tokens: number;
    completion_tokens: number;
  };
};

export function HealthSection({ health }: { health: Health }) {
  return (
    <section class="section health">
      <h2>Health</h2>
      <p>{health.sentence}</p>
      <p class="muted">
        Settings file: <code>{health.settings_file}</code>
        {health.last_event
          ? ` · last change: ${health.last_event.ref} at ${health.last_event.ts.slice(0, 16).replace("T", " ")}`
          : ""}
      </p>
    </section>
  );
}

export function UsageSection({ usage }: { usage: UsageSummary | null }) {
  return (
    <section class="section">
      <h2>Model usage</h2>
      {usage && usage.totals.calls > 0 ? (
        <>
          <p class="muted">
            {usage.totals.calls} calls · {usage.totals.prompt_tokens} input
            tokens · {usage.totals.completion_tokens} output tokens in the last
            30 days. Prompts and note text are not stored.
          </p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Day</th>
                  <th>Purpose</th>
                  <th>Model</th>
                  <th>Calls</th>
                  <th>Tokens</th>
                </tr>
              </thead>
              <tbody>
                {usage.items.slice(0, 30).map((item) => (
                  <tr key={`${item.day}-${item.purpose}-${item.model}`}>
                    <td>{item.day}</td>
                    <td>{item.purpose}</td>
                    <td class="muted">{item.model}</td>
                    <td>{item.calls}</td>
                    <td>{item.prompt_tokens + item.completion_tokens}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <p class="muted">
          No model calls recorded yet. The audit stores model, purpose, latency
          and token counts only.
        </p>
      )}
    </section>
  );
}

export function SettingsGroup({
  group,
  entries,
  open,
  searching,
  testState,
  onToggle,
  onTest,
  renderControl,
}: {
  group: string;
  entries: SettingItem[];
  open: boolean;
  searching: boolean;
  testState: string;
  onToggle: () => void;
  onTest: () => void;
  renderControl: (item: SettingItem) => ComponentChild;
}) {
  return (
    <section class="section">
      <button
        class="group-head"
        type="button"
        aria-expanded={open || searching}
        onClick={onToggle}
      >
        <span>{group}</span>
        <span class="muted">{entries.length}</span>
      </button>
      {open || searching ? (
        <>
          {entries.map(renderControl)}
          {group === "Answers" || group === "How meaning is compared" ? (
            <div class="toolbar">
              <button class="button ghost" type="button" onClick={onTest}>
                Test connection
              </button>
              <span class="muted">{testState}</span>
            </div>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
