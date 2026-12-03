import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import { source } from "../../store";

export function SourcePanel() {
  const text = useSignal("");

  useEffect(() => {
    const current = source.value;
    if (!current) return;

    let cancelled = false;
    api
      .note(current.path)
      .then((data) => {
        if (!cancelled) text.value = data.text;
      })
      .catch(() => {
        if (!cancelled) text.value = "";
      });

    return () => {
      cancelled = true;
    };
  }, [source.value]);

  const current = source.value;
  if (!current) {
    return null;
  }

  const body = text.value;
  const start = current.start;
  const end = current.end;

  return (
    <aside class="panel">
      <h2>Source</h2>
      <p class="muted">{current.path}</p>
      <pre class="note-text">
        {start !== null && end !== null && body ? (
          <>
            {body.slice(0, start)}
            <mark class="passage">{body.slice(start, end)}</mark>
            {body.slice(end)}
          </>
        ) : (
          body
        )}
      </pre>
    </aside>
  );
}
