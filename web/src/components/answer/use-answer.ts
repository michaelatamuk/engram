import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api, csrfToken } from "../../api/client";
import type { Source } from "../../api/types";
import { pushToast } from "../../store";

const NO_ANSWER = "The knowledge base has no information about this.";
const TIMEOUT_MS = 60_000;

export type AnswerStatus = "idle" | "streaming" | "done" | "empty" | "error";

export function useAnswer(question: string, request: number) {
  const text = useSignal("");
  const sources = useSignal<Source[]>([]);
  const status = useSignal<AnswerStatus>("idle");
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
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": await csrfToken(),
          },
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
        if (run !== runs.current) return;
        if (controller.signal.aborted) {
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
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": await csrfToken(),
      },
      body: JSON.stringify({ content }),
    });
    pushToast("Saved to inbox");
  };

  const sendFeedback = async (useful: boolean) => {
    await fetch("/api/feedback", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRF-Token": await csrfToken(),
      },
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

  return {
    text,
    sources,
    status,
    error,
    feedback,
    unsupported,
    copy,
    save,
    sendFeedback,
    check,
  };
}
