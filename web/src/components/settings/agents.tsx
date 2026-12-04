import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type {
  AgentCall,
  AgentSummary,
} from "../../api/endpoints/agents";

export function AgentActivityPanel() {
  const items = useSignal<AgentCall[] | null>(null);
  const summary = useSignal<AgentSummary | null>(null);
  const error = useSignal("");

  useEffect(() => {
    api
      .agentActivity()
      .then((data) => {
        items.value = data.items;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });
    api
      .agentSummary()
      .then((data) => {
        summary.value = data;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });
  }, []);

  return (
    <section class="section">
      <h2>Agent activity</h2>
      <p class="muted">
        Recent MCP tool calls. Prompts and note text are never logged.
      </p>
      {summary.value ? (
        <p class="muted">
          {summary.value.total} calls · today {summary.value.today} · errors{" "}
          {summary.value.errors} · p50 {summary.value.p50_ms} ms · p95{" "}
          {summary.value.p95_ms} ms
          {summary.value.by_tool.length > 0
            ? ` · top ${summary.value.by_tool
                .slice(0, 3)
                .map((item) => `${item.name} (${item.calls})`)
                .join(", ")}`
            : ""}
        </p>
      ) : null}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {items.value === null ? (
        <p class="muted">Loading…</p>
      ) : items.value.length === 0 ? (
        <p class="muted">No agent calls yet.</p>
      ) : (
        <ul>
          {items.value.map((item) => (
            <li key={`${item.ts}-${item.tool}-${item.duration_ms}`}>
              <strong>{item.tool}</strong>{" "}
              <span class="muted">
                {item.agent || "unknown"} · {item.ok ? "ok" : "failed"} ·{" "}
                {item.transport} ·{" "}
                {item.duration_ms.toFixed(1)} ms ·{" "}
                {item.ts.slice(0, 19).replace("T", " ")}
                {item.error ? ` · ${item.error}` : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
