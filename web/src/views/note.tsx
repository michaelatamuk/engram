import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { RelatedHit } from "../api/types";
import { navigate } from "../store";

export function NoteView({ path }: { path: string }) {
  const text = useSignal("");
  const related = useSignal<RelatedHit[]>([]);
  const error = useSignal("");

  useEffect(() => {
    if (!path) return;

    let cancelled = false;
    api
      .note(path)
      .then((data) => {
        if (!cancelled) text.value = data.text;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });

    api
      .related(path)
      .then((data) => {
        if (!cancelled) related.value = data.items;
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, [path]);

  if (!path) {
    return <div class="empty">No note selected.</div>;
  }

  if (error.value) {
    return (
      <div class="panel">
        <h2>Could not open the note</h2>
        <p class="muted">{error.value}</p>
      </div>
    );
  }

  return (
    <>
      <div>
        <p class="muted">{path}</p>
        <pre class="note-text">{text.value}</pre>
      </div>
      <aside class="panel">
        <h2>Related</h2>
        {related.value.length === 0 ? (
          <p class="muted">Nothing related yet.</p>
        ) : (
          related.value.map((item) => (
            <p key={item.path}>
              <a
                href={`/note?path=${encodeURIComponent(item.path)}`}
                onClick={(event) => {
                  event.preventDefault();
                  navigate({ name: "note", path: item.path });
                }}
              >
                {item.path}
              </a>
              <br />
              <span class="muted">
                {item.score.toFixed(3)} · {item.reason}
              </span>
            </p>
          ))
        )}
      </aside>
    </>
  );
}
