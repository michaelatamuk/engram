import { api } from "../../api/client";
import type { NoteResponse } from "../../api/types";
import { headings, type NoteController } from "../../hooks/use-note";
import { navigate } from "../../store";

export function NoteSidebar({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: NoteController;
}) {
  const {
    note,
    links,
    related,
    draft,
    tagInput,
    highlights,
    props,
    propDrafts,
    propChecked,
    saveProperty,
    dropHighlight,
  } = controller;

  return (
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
            const id = `prop-${def.name.replace(/[^a-z0-9]+/gi, "-")}`;
            return (
              <label class="property" key={def.name} for={id}>
                <span>{def.name}</span>
                {def.type === "checkbox" ? (
                  <input
                    id={id}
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
                    id={id}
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
                    id={id}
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
        <h2>Highlights</h2>
        {highlights.value.length === 0 ? (
          <p class="muted">Select a passage to highlight it.</p>
        ) : (
          <ul class="annotations">
            {highlights.value.map((item) => (
              <li key={item.id}>
                <blockquote>“{item.quote}”</blockquote>
                {item.comment ? <p>{item.comment}</p> : null}
                <button
                  class="chip"
                  type="button"
                  title="Delete this highlight"
                  onClick={() => dropHighlight(item.id)}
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
              <li key={`in-${link.src}`}>← {link.src}</li>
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
  );
}
