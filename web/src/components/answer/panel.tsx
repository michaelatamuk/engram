import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import type { Source } from "../../api/types";
import { pushToast, source } from "../../store";

const NO_ANSWER = "The knowledge base has no information about this.";
const TIMEOUT_MS = 60_000;

export function AnswerPanel({
  question,
  request,
}: {
  question: string;
  request: number;
}) {
  const text = useSignal("");
  const sources = useSignal<Source[]>([]);
  const status = useSignal<"idle" | "streaming" | "done" | "empty" | "error">(
    "idle",
  );
  const error = useSignal("");
  const runs = useRef(0);
  const history = useRef<{ q: string; a: string }[]>([]);
  const feedback = useSignal<"useful" | "not" | null>(null);
  const unsupported = useSignal<string[]>([]);

  useEffect(() => {
    if (request === 0) return;

    const run = ++runs.current;
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), TIMEOUT_MS);

    text.value = "";
    sources.value = [];
    error.value = "";
    status.value = "streaming";
    feedback.value = null;

    const apply = (event: {
      type: string;
      text?: string;
      error?: string;
      sources?: Source[];
    }) => {
      if (event.type === "sources") {
        sources.value = event.sources ?? [];
      } else if (event.type === "delta") {
        text.value += event.text ?? "";
      } else if (event.type === "error") {
        error.value = event.error ?? "unknown error";
        status.value = "error";
      }
    };

    (async () => {
      try {
        const response = await fetch("/api/ask/stream", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ q: question, history: history.current }),
          credentials: "same-origin",
          signal: controller.signal,
        });

        if (!response.ok || !response.body) {
          throw new Error(`${response.status} ${response.statusText}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          if (run !== runs.current) return;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n");
          buffer = lines.pop() ?? "";
          for (const line of lines) {
            if (!line.trim()) continue;
            apply(JSON.parse(line));
          }
        }

        if (run !== runs.current || status.value === "error") return;
        status.value = text.value === NO_ANSWER ? "empty" : "done";
        if (status.value === "done") {
          history.current = [
            ...history.current,
            { q: question, a: text.value },
          ].slice(-2);
        }
      } catch (cause) {
        if (run !== runs.current) return;        if (controller.signal.aborted) {
          error.value = "The model endpoint did not answer in time.";
        } else {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
        status.value = "error";
      } finally {
        window.clearTimeout(timer);
      }
    })();
  }, [request]);

  if (status.value === "idle") {
    return null;
  }

  const copy = async () => {
    const citations = sources.value
      .map((item) => `[${item.n}] ${item.path} › ${item.heading}`)
      .join("\n");
    await navigator.clipboard.writeText(`${text.value}\n\n${citations}`);
    pushToast("Answer copied");
  };

  const save = async () => {
    const citations = sources.value
      .map((item) => `- [${item.n}] ${item.path} › ${item.heading}`)
      .join("\n");
    const content = `# ${question}\n\n${text.value}\n\n## Sources\n\n${citations}\n`;
    await fetch("/api/notes", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ content }),
    });
    pushToast("Saved to inbox");
  };

  const sendFeedback = async (useful: boolean) => {
    await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ q: question, useful, sources: sources.value }),
    });
    feedback.value = useful ? "useful" : "not";
    pushToast("Thanks, that helps");
  };

  const check = async () => {
    const data = await api.verify(question, text.value);
    unsupported.value = data.unsupported ?? [];
    if (data.error) pushToast(data.error);
  };

  return (
    <div
      class={`panel answer ${status.value}`}
      aria-busy={status.value === "streaming"}
    >
      <h2>Answer</h2>
      <p class="visually-hidden" aria-live="polite">
        {status.value === "streaming"
          ? "Generating an answer"
          : status.value === "done"
            ? "Answer ready"
            : ""}
      </p>

      {status.value === "error" ? (
        <>
          <p class="muted">
            The answer model is unavailable. Search still works.
          </p>
          <p class="muted">{error.value}</p>
        </>
      ) : (
        <>
          <div class="answer-text">{text.value}</div>
          {status.value === "streaming" ? <span class="caret" /> : null}
          {status.value === "done" ? (
            <>
              <div class="answer-actions">
                <button class="button ghost" type="button" onClick={copy}>
                  Copy with sources
                </button>
                <button class="button ghost" type="button" onClick={save}>
                  Save as note
                </button>
              </div>
              <div class="answer-actions">
                <button class="button ghost" type="button" onClick={check}>
                  Check citations
                </button>
              </div>
              {unsupported.value.length > 0 ? (
                <div class="panel warning">
                  <h2>Not supported by the sources</h2>
                  <ul>
                    {unsupported.value.map((line) => (
                      <li key={line}>{line}</li>
                    ))}
                  </ul>
                </div>
              ) : null}
              <div class="answer-actions">
                <button
                  class="button ghost"
                  type="button"
                  disabled={feedback.value !== null}
                  onClick={() => sendFeedback(true)}
                >
                  {feedback.value === "useful" ? "Marked useful" : "Useful"}
                </button>
                <button
                  class="button ghost"
                  type="button"
                  disabled={feedback.value !== null}
                  onClick={() => sendFeedback(false)}
                >
                  {feedback.value === "not" ? "Marked not useful" : "Not useful"}
                </button>
              </div>
            </>
          ) : null}
        </>
      )}

      {sources.value.length > 0 && status.value !== "error" ? (
        <div class="chips">
          {sources.value.map((item) => (
            <button
              class="chip"
              type="button"
              key={item.n}
              title={`${item.path} › ${item.heading}`}
              onClick={() => {
                source.value = {
                  path: item.path,
                  start: item.start ?? null,
                  end: item.end ?? null,
                };
              }}
            >
              {item.n}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
