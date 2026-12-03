import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type {
  Annotation,
  LinksResponse,
  NoteProperties,
  NoteResponse,
  RelatedHit,
  Stats,
} from "../api/types";import { Markdown } from "../components/markdown";
import {
  cacheNote,
  cachedNote,
  enqueueSave,
  isOfflineError,
  queueFor,
  removeQueue,
  syncStatus,
  type QueueItem,
} from "../lib/offline";
import { navigate, pushToast } from "../store";

const EMPTY_LINKS: LinksResponse = { backlinks: [], outgoing: [] };

function headings(text: string): string[] {
  return text
    .split("\n")
    .filter((line) => /^#{1,3}\s+/.test(line))
    .map((line) => line.replace(/^#{1,3}\s+/, "").trim());
}

function readingMinutes(text: string): number {
  const words = text.split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 200));
}

function bodyOf(raw: string): string {
  const match = raw.match(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/);
  return match ? raw.slice(match[0].length) : raw;
}

export function NoteView({ path }: { path: string }) {
  const note = useSignal<NoteResponse | null>(null);
  const links = useSignal<LinksResponse>(EMPTY_LINKS);
  const related = useSignal<RelatedHit[]>([]);
  const draft = useSignal("");
  const mode = useSignal<"view" | "edit" | "rename">("view");
  const conflict = useSignal(false);
  const error = useSignal("");
  const newName = useSignal("");
  const confirming = useSignal(false);
  const vault = useSignal<Stats | null>(null);
  const tagInput = useSignal("");
  const annotations = useSignal<Annotation[]>([]);
  const picked = useSignal("");
  const comment = useSignal("");
  const props = useSignal<NoteProperties>({ schema: [], values: {} });
  const propDrafts = useSignal<Record<string, string>>({});
  const propChecked = useSignal<Record<string, boolean>>({});
  const offlineCopy = useSignal(false);
  const queued = useSignal<QueueItem | null>(null);

  function syncProperties(data: NoteProperties) {
    props.value = data;
    const drafts: Record<string, string> = {};
    const checks: Record<string, boolean> = {};
    for (const [name, value] of Object.entries(data.values)) {
      const text = Array.isArray(value) ? value.join(", ") : String(value);
      drafts[name] = text;
      checks[name] = text.toLowerCase() === "true";
    }
    propDrafts.value = drafts;
    propChecked.value = checks;
  }

  useEffect(() => {
    api
      .stats()
      .then((data) => {
        vault.value = data;
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!path) return;
    let cancelled = false;

    picked.value = "";
    comment.value = "";
    offlineCopy.value = false;

    api
      .note(path)
      .then((data) => {
        if (cancelled) return;
        note.value = data;
        draft.value = data.raw;
        void cacheNote(data);
      })
      .catch(async (cause: unknown) => {
        const cached = await cachedNote(path);
        if (cancelled) return;
        if (cached) {
          note.value = cached;
          draft.value = cached.raw;
          offlineCopy.value = true;
          error.value = "";
        } else {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });

    void queueFor(path).then((item) => {
      if (!cancelled) queued.value = item;
    });

    api
      .links(path)
      .then((data) => {
        if (!cancelled) links.value = data;
      })
      .catch(() => undefined);

    api
      .related(path)
      .then((data) => {
        if (!cancelled) related.value = data.items;
      })
      .catch(() => undefined);

    api
      .annotations(path)
      .then((data) => {
        if (!cancelled) annotations.value = data.items;
      })
      .catch(() => undefined);

    api
      .properties(path)
      .then((data) => {
        if (!cancelled) syncProperties(data);
      })
      .catch(() => undefined);

    return () => {
      cancelled = true;
    };
  }, [path]);

  if (!path) {
    return <div class="empty">No note selected.</div>;
  }

  if (error.value && !note.value) {
    return (
      <div class="panel">
        <h2>Could not open the note</h2>
        <p class="muted">{error.value}</p>
      </div>
    );
  }

  if (!note.value) {
    return <div class="skeleton" />;
  }

  const current = note.value;
  const status = syncStatus.value[path] ?? (queued.value ? "pending" : "synced");

  const save = async () => {
    try {
      await api.saveNote(path, draft.value, current.sha);
      const fresh = await api.note(path);
      note.value = fresh;
      draft.value = fresh.raw;
      conflict.value = false;
      offlineCopy.value = false;
      queued.value = null;
      mode.value = "view";
      void cacheNote(fresh);
      pushToast("Saved");
    } catch (cause) {
      if (isOfflineError(cause)) {
        const item = await enqueueSave(current, draft.value);
        queued.value = item;
        const offlineNote = {
          ...current,
          raw: draft.value,
          text: bodyOf(draft.value),
        };
        note.value = offlineNote;
        void cacheNote(offlineNote);
        offlineCopy.value = true;
        mode.value = "view";
        pushToast("Saved on this device; it will sync when online");
        return;
      }
      const status = (cause as { status?: number }).status;
      conflict.value = status === 409;
      error.value = cause instanceof Error ? cause.message : String(cause);
      if (!conflict.value) pushToast(error.value);
    }
  };

  const resolveQueued = async (choice: "mine" | "theirs" | "both") => {
    const item = queued.value;
    if (!item) return;
    try {
      if (choice === "theirs") {
        await removeQueue(item.id);
        const fresh = await api.note(path);
        note.value = fresh;
        draft.value = fresh.raw;
        queued.value = null;
        return;
      }
      if (choice === "both") {
        const result = await api.saveCapture(bodyOf(item.content), []);
        await removeQueue(item.id);
        queued.value = null;
        pushToast("Your version was saved as a new note");
        navigate({ name: "note", path: result.path });
        return;
      }

      const fresh = await api.note(path);
      await api.saveNote(path, item.content, fresh.sha);
      await removeQueue(item.id);
      const updated = await api.note(path);
      note.value = updated;
      draft.value = updated.raw;
      queued.value = null;
      conflict.value = false;
      pushToast("Your version is saved");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  const remove = async () => {
    if (!confirming.value) {
      confirming.value = true;
      return;
    }
    await api.deleteNote(path);
    pushToast("Moved to trash");
    navigate({ name: "digest" });
  };

  const download = async (format: "md" | "html") => {
    const result = await api.exportNote(path, format);
    const blob = new Blob([result.text], { type: result.media });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = result.filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const rename = async () => {
    const target = newName.value.trim();
    if (!target) return;
    try {
      await api.renameNote(path, target);
      navigate({ name: "note", path: target });
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  const addAnnotation = async () => {
    if (!picked.value.trim()) return;
    await api.annotate(path, picked.value, comment.value);
    const data = await api.annotations(path);
    annotations.value = data.items;
    picked.value = "";
    comment.value = "";
    pushToast("Annotation saved");
  };

  const dropAnnotation = async (id: number) => {
    await api.deleteAnnotation(id);
    annotations.value = annotations.value.filter((item) => item.id !== id);
  };

  const saveProperty = async (name: string, kind: string, raw: string) => {
    let value: unknown = raw;
    if (kind === "checkbox") value = propChecked.value[name] ?? false;
    if (kind === "multi-select") {
      value = raw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
    }
    try {
      await api.setProperty(path, name, value);
      const [fresh, freshProps] = await Promise.all([
        api.note(path),
        api.properties(path),
      ]);
      note.value = fresh;
      draft.value = fresh.raw;
      syncProperties(freshProps);
      pushToast("Property saved");
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    }
  };

  return (
    <>
      <div>
        <p class="muted">
          {path} · {readingMinutes(current.text)} min ·{" "}
          {current.modified.slice(0, 16).replace("T", " ")}
          {vault.value?.obsidian ? (
            <>
              {" · "}
              <a
                href={`obsidian://open?vault=${encodeURIComponent(
                  vault.value.vault_name,
                )}&file=${encodeURIComponent(path.replace(/\.md$/, ""))}`}
              >
                Open in Obsidian
              </a>
            </>
          ) : null}
        </p>

        <div class="badges">
          {!offlineCopy.value ? (
            <span class={status === "synced" ? "chip sync" : "chip sync pending"}>
              {status === "synced" ? "synced" : status}
            </span>
          ) : null}
          {offlineCopy.value ? (
            <span class="chip">offline copy</span>
          ) : null}
        </div>

        {queued.value && (status === "conflict" || status === "failed") ? (
          <div class="panel warning sync-panel" role="alert">
            <h2>
              {status === "conflict"
                ? "This note changed elsewhere"
                : "This change did not reach the server"}
            </h2>
            <p class="muted">
              Your offline version starts: “{queued.value.content.slice(0, 120)}”
            </p>
            {queued.value.error ? (
              <p class="muted">{queued.value.error}</p>
            ) : null}
            <div class="toolbar">
              <button
                class="button"
                type="button"
                onClick={() => resolveQueued("mine")}
              >
                Keep mine
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => resolveQueued("theirs")}
              >
                Keep theirs
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => resolveQueued("both")}
              >
                Keep both
              </button>
            </div>
          </div>
        ) : null}

        <div class="toolbar">
          {mode.value === "view" ? (
            <>
              <button class="button ghost" type="button" onClick={() => (mode.value = "edit")}>
                Edit
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => {
                  newName.value = path;
                  mode.value = "rename";
                }}
              >
                Rename
              </button>
              <button class="button ghost" type="button" onClick={remove}>
                {confirming.value ? "Confirm delete" : "Delete"}
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => void download("md")}
              >
                Export .md
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => void download("html")}
              >
                Export .html
              </button>
            </>
          ) : null}
        </div>

        {mode.value === "rename" ? (
          <div class="toolbar">
            <input
              value={newName.value}
              aria-label="New path"
              onInput={(event) => {
                newName.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button class="button" type="button" onClick={rename}>
              Rename
            </button>
            <button class="button ghost" type="button" onClick={() => (mode.value = "view")}>
              Cancel
            </button>
          </div>
        ) : null}

        {mode.value === "edit" ? (
          <>
            {conflict.value ? (
              <div class="panel warning">
                <h2>This note changed while you were editing</h2>
                <p class="muted">{error.value}</p>
                <div class="toolbar">
                  <button
                    class="button ghost"
                    type="button"
                    onClick={async () => {
                      const fresh = await api.note(path);
                      note.value = fresh;
                      draft.value = fresh.raw;
                      conflict.value = false;
                    }}
                  >
                    Load their version
                  </button>
                  <button
                    class="button"
                    type="button"
                    onClick={async () => {
                      const fresh = await api.note(path);
                      note.value = fresh;
                      await save();
                    }}
                  >
                    Keep mine
                  </button>
                </div>
              </div>
            ) : null}

            <div class="split">
              <textarea
                class="editor"
                value={draft.value}
                aria-label="Note source"
                onInput={(event) => {
                  draft.value = (event.currentTarget as HTMLTextAreaElement).value;
                }}
              />
              <div class="preview">
                <Markdown text={draft.value} />
              </div>
            </div>

            <div class="toolbar">
              <button class="button" type="button" onClick={save}>
                Save
              </button>
              <button
                class="button ghost"
                type="button"
                onClick={() => {
                  draft.value = current.raw;
                  mode.value = "view";
                }}
              >
                Cancel
              </button>
            </div>
          </>
        ) : (
          <div
            class="note-body"
            onMouseUp={() => {
              const selection = window.getSelection();
              const text = selection?.toString().trim() ?? "";
              if (text.length > 1) picked.value = text;
            }}
          >
            {picked.value ? (
              <div class="panel annotation-bar">
                <p class="muted">Adding a note to:</p>
                <blockquote>“{picked.value.slice(0, 240)}”</blockquote>
                <div class="toolbar">
                  <input
                    value={comment.value}
                    placeholder="Why does this matter? (optional)"
                    aria-label="Annotation comment"
                    onInput={(event) => {
                      comment.value = (event.currentTarget as HTMLInputElement).value;
                    }}
                  />
                  <button class="button" type="button" onClick={addAnnotation}>
                    Save annotation
                  </button>
                  <button
                    class="button ghost"
                    type="button"
                    onClick={() => {
                      picked.value = "";
                      comment.value = "";
                    }}
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : null}
            <Markdown text={current.text} />
          </div>
        )}
      </div>

      <aside>
        <div class="panel">
          <h2>Tags</h2>
          <div class="chips">
            {current.tags.length === 0 ? (
              <span class="muted">No tags yet.</span>
            ) : (
              current.tags.map((tag) => (
                <button
                  class="chip filter"
                  type="button"
                  key={tag}
                  title="Remove this tag"
                  onClick={async () => {
                    await api.setTags(
                      path,
                      current.tags.filter((item) => item !== tag),
                    );
                    const fresh = await api.note(path);
                    note.value = fresh;
                    draft.value = fresh.raw;
                  }}
                >
                  {tag} ×
                </button>
              ))
            )}
          </div>
          <div class="toolbar" style="margin-top:8px">
            <input
              value={tagInput.value}
              placeholder="add a tag"
              aria-label="Add a tag"
              onInput={(event) => {
                tagInput.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button
              class="button ghost"
              type="button"
              onClick={async () => {
                const tag = tagInput.value.trim();
                if (!tag) return;
                await api.setTags(path, [...current.tags, tag]);
                tagInput.value = "";
                const fresh = await api.note(path);
                note.value = fresh;
                draft.value = fresh.raw;
              }}
            >
              Add
            </button>
          </div>
        </div>

        {props.value.schema.length > 0 ? (
          <div class="panel" style="margin-top:16px">
            <h2>Properties</h2>
            {props.value.schema.map((def) => {
              const value = props.value.values[def.name];
              const text =
                propDrafts.value[def.name] ??
                (Array.isArray(value) ? value.join(", ") : String(value ?? ""));
              return (
                <label class="property" key={def.name}>
                  <span>{def.name}</span>
                  {def.type === "checkbox" ? (
                    <input
                      type="checkbox"
                      checked={propChecked.value[def.name] ?? false}
                      onChange={(event) => {
                        const checked = (
                          event.currentTarget as HTMLInputElement
                        ).checked;
                        propChecked.value = {
                          ...propChecked.value,
                          [def.name]: checked,
                        };
                        void saveProperty(
                          def.name,
                          def.type,
                          checked ? "true" : "false",
                        );
                      }}
                    />
                  ) : def.type === "select" ? (
                    <select
                      value={text}
                      onChange={(event) => {
                        const next = (event.currentTarget as HTMLSelectElement)
                          .value;
                        propDrafts.value = {
                          ...propDrafts.value,
                          [def.name]: next,
                        };
                        void saveProperty(def.name, def.type, next);
                      }}
                    >
                      <option value="">—</option>
                      {def.options.map((option) => (
                        <option value={option} key={option}>
                          {option}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type={
                        def.type === "number"
                          ? "number"
                          : def.type === "date"
                            ? "date"
                            : "text"
                      }
                      value={text}
                      placeholder={
                        def.type === "multi-select"
                          ? "comma, separated"
                          : def.type
                      }
                      onInput={(event) => {
                        propDrafts.value = {
                          ...propDrafts.value,
                          [def.name]: (event.currentTarget as HTMLInputElement)
                            .value,
                        };
                      }}
                      onBlur={() =>
                        void saveProperty(
                          def.name,
                          def.type,
                          propDrafts.value[def.name] ?? "",
                        )
                      }
                    />
                  )}
                </label>
              );
            })}
          </div>
        ) : null}

        <div class="panel" style="margin-top:16px">
          <h2>Annotations</h2>
          {annotations.value.length === 0 ? (
            <p class="muted">Select a passage to highlight it.</p>
          ) : (
            <ul class="annotations">
              {annotations.value.map((item) => (
                <li key={item.id}>
                  <blockquote>“{item.quote}”</blockquote>
                  {item.comment ? <p>{item.comment}</p> : null}
                  <button
                    class="chip"
                    type="button"
                    title="Delete this annotation"
                    onClick={() => dropAnnotation(item.id)}
                  >
                    remove
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div class="panel" style="margin-top:16px">
          <h2>Link explorer</h2>
          <p>
            <a
              href={`/graph?path=${encodeURIComponent(path)}`}
              onClick={(event) => {
                event.preventDefault();
                navigate({ name: "graph", path });
              }}
            >
              Explore the neighbourhood
            </a>
          </p>
        </div>

        {headings(current.text).length > 0 ? (
          <div class="panel">
            <h2>Contents</h2>
            <ul>
              {headings(current.text).map((heading) => (
                <li key={heading}>{heading}</li>
              ))}
            </ul>
          </div>
        ) : null}

        <div class="panel" style="margin-top:16px">
          <h2>Links</h2>
          {links.value.backlinks.length === 0 && links.value.outgoing.length === 0 ? (
            <p class="muted">No links yet.</p>
          ) : (
            <ul>
              {links.value.backlinks.map((link) => (
                <li key={`in-${link.src}`}>
                  ← {link.src}
                </li>
              ))}
              {links.value.outgoing.map((link) => (
                <li key={`out-${link.dst}`} class="muted">
                  → {link.dst}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div class="panel" style="margin-top:16px">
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
        </div>
      </aside>
    </>
  );
}
