import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Digest } from "../api/types";
import { navigate } from "../store";

function Section({ title, children }: { title: string; children: unknown }) {
  return (
    <section class="section">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function DigestView() {
  const data = useSignal<Digest | null>(null);
  const error = useSignal("");

  useEffect(() => {
    api
      .digest()
      .then((digest) => {
        data.value = digest;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });
  }, []);

  if (error.value) {
    return (
      <div class="panel">
        <h2>Could not load the digest</h2>
        <p class="muted">{error.value}</p>
      </div>
    );
  }

  if (!data.value) {
    return (
      <>
        <div class="skeleton" />
        <div class="skeleton" />
      </>
    );
  }

  const digest = data.value;
  const link = (path: string) => (
    <a
      href={`/note?path=${encodeURIComponent(path)}`}
      onClick={(event) => {
        event.preventDefault();
        navigate({ name: "note", path });
      }}
    >
      {path}
    </a>
  );

  return (
    <div>
      <h1>Digest {digest.date}</h1>

      {digest.tasks.length > 0 ? (
        <Section title="Open tasks">
          <ul>
            {digest.tasks.map((item) => (
              <li key={`${item.path}-${item.task}`}>
                {item.task} <span class="muted">({link(item.path)})</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.projects.length > 0 ? (
        <Section title="Projects in motion">
          <ul>
            {digest.projects.map((item) => (
              <li key={item.project}>
                {item.project} <span class="muted">· {item.notes} notes</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.on_this_day.length > 0 ? (
        <Section title="On this day">
          <ul>
            {digest.on_this_day.map((item) => (
              <li key={item.path}>
                <span class="muted">{item.created.slice(0, 10)}</span> {link(item.path)}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.zero_results.length > 0 ? (
        <Section title="Questions with no answer">
          <ul>
            {digest.zero_results.map((item) => (
              <li key={item.text}>
                “{item.text}” <span class="muted">· {item.attempts}x</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.serendipity ? (
        <Section title="Worth revisiting">
          <p>{link(digest.serendipity)}</p>
        </Section>
      ) : null}

      {digest.saved.length > 0 ? (
        <Section title="Saved searches">
          <ul>
            {digest.saved.map((item) => (
              <li key={item.name}>
                {item.name} <span class="muted">· {item.count} results</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.tasks.length === 0 &&
      digest.projects.length === 0 &&
      digest.on_this_day.length === 0 &&
      digest.zero_results.length === 0 ? (
        <div class="empty">Nothing to resurface yet. Capture or write a note.</div>
      ) : null}
    </div>
  );
}
