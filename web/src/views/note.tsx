import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { LinksResponse, NoteResponse, RelatedHit, Stats } from "../api/types";
import { Markdown } from "../components/markdown";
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

    api
      .note(path)
      .then((data) => {
        if (cancelled) return;
        note.value = data;
        draft.value = data.raw;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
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

  const save = async () => {
    try {
      await api.saveNote(path, draft.value, current.sha);
      const fresh = await api.note(path);
      note.value = fresh;
      draft.value = fresh.raw;
      conflict.value = false;
      mode.value = "view";
      pushToast("Saved");
    } catch (cause) {
      const status = (cause as { status?: number }).status;
      conflict.value = status === 409;
      error.value = cause instanceof Error ? cause.message : String(cause);
      if (!conflict.value) pushToast(error.value);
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
          <Markdown text={current.text} />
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
