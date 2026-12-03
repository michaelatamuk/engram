import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Digest, Stats } from "../api/types";
import { captureOpen, navigate } from "../store";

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
  const stats = useSignal<Stats | null>(null);

  useEffect(() => {
    api
      .digest()
      .then((digest) => {
        data.value = digest;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });

    api
      .stats()
      .then((value) => {
        stats.value = value;
      })
      .catch(() => undefined);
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

  const downloadDigest = async () => {
    const result = await api.exportDigest();
    const blob = new Blob([result.text], { type: result.media });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = result.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  if (stats.value && stats.value.welcome_only) {
    return (
      <div class="onboarding">
        <span class="mark" aria-hidden="true" />
        <h1>Your second brain is empty</h1>
        <p class="muted">
          Capture a thought, drop a markdown file anywhere on this page, or give
          engram a link to read. Everything lands in the inbox and is indexed
          immediately.
        </p>
        <div class="toolbar">
          <button
            class="button"
            type="button"
            onClick={() => {
              captureOpen.value = true;
            }}
          >
            Capture something
          </button>
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              captureOpen.value = true;
            }}
          >
            Add a link
          </button>
        </div>
        <p class="muted">
          You can also write files into <code>{stats.value.vault}</code> and run
          a reindex from Settings.
        </p>
      </div>
    );
  }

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
      <div class="settings-head">
        <h1>Digest {digest.date}</h1>
        <button class="button ghost" type="button" onClick={downloadDigest}>
          Export .md
        </button>
      </div>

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
                {item.stale ? <span class="muted"> · stale</span> : null}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.reviews?.length > 0 ? (
        <Section title="Reviews due">
          <ul>
            {digest.reviews.map((item) => (
              <li key={item.id}>
                “{item.quote}” <span class="muted">({link(item.path)})</span>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {digest.tasks.length === 0 &&
      digest.projects.length === 0 &&
      digest.on_this_day.length === 0 &&
      digest.zero_results.length === 0 &&
      (digest.reviews?.length ?? 0) === 0 ? (
        <div class="empty">Nothing to resurface yet. Capture or write a note.</div>
      ) : null}
    </div>
  );
}
