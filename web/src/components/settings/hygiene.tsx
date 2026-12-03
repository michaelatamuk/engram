import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { HygieneReport } from "../../api/endpoints/hygiene";
import { navigate } from "../../store";

function NoteLink({ path }: { path: string }) {
  return (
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
}

export function HygienePanel() {
  const report = useSignal<HygieneReport | null>(null);
  const error = useSignal("");
  const busy = useSignal(false);

  const load = async () => {
    busy.value = true;
    try {
      report.value = await api.report();
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = false;
    }
  };

  useEffect(() => {
    void load();
  }, []);

  return (
    <section class="section">
      <h2>Vault health</h2>
      <p class="muted">
        Duplicates, missing and broken links, orphans and stale notes. Accept or
        reject the proposals below; nothing is rewritten here.
      </p>
      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          disabled={busy.value}
          onClick={() => void load()}
        >
          {busy.value ? "Checking…" : "Refresh"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {report.value ? (
        <>
          <p class="muted">
            {report.value.files} notes · {report.value.counts.duplicates}{" "}
            duplicate, {report.value.counts.missing_links} missing links,{" "}
            {report.value.counts.broken_links} broken links,{" "}
            {report.value.counts.orphans} orphans, {report.value.counts.stale}{" "}
            stale
          </p>
          {report.value.duplicates.length > 0 ? (
            <>
              <h3>Duplicates</h3>
              <ul>
                {report.value.duplicates.map((item) => (
                  <li key={item.id}>
                    keep <NoteLink path={item.keep} /> · drop{" "}
                    <NoteLink path={item.drop} />
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {report.value.broken_links.length > 0 ? (
            <>
              <h3>Broken links</h3>
              <ul>
                {report.value.broken_links.map((item) => (
                  <li key={`${item.src}-${item.dst}`}>
                    <NoteLink path={item.src} /> → {item.dst}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {report.value.orphans.length > 0 ? (
            <>
              <h3>Orphans</h3>
              <ul>
                {report.value.orphans.map((path) => (
                  <li key={path}>
                    <NoteLink path={path} />
                  </li>
                ))}
              </ul>
            </>
          ) : null}
          {report.value.stale.length > 0 ? (
            <>
              <h3>Stale notes</h3>
              <ul>
                {report.value.stale.map((item) => (
                  <li key={item.path}>
                    <NoteLink path={item.path} />{" "}
                    <span class="muted">{item.modified.slice(0, 10)}</span>
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </>
      ) : null}
    </section>
  );
}
