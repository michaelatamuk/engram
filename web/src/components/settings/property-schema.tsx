import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import type { PropertyDef, PropertyType } from "../../api/types";
import { pushToast } from "../../store";

const TYPES: PropertyType[] = [
  "text",
  "number",
  "date",
  "select",
  "multi-select",
  "checkbox",
  "url",
  "person",
];

const EMPTY: PropertyDef = {
  name: "",
  type: "text",
  scope: "",
  options: [],
};

export function PropertySchemaPanel() {
  const rows = useSignal<PropertyDef[]>([]);
  const loaded = useSignal(false);
  const busy = useSignal(false);
  const error = useSignal("");
  const notice = useSignal("");

  useEffect(() => {
    api
      .schema()
      .then((data) => {
        rows.value = data.properties;
        loaded.value = true;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
        loaded.value = true;
      });
  }, []);

  const update = (index: number, patch: Partial<PropertyDef>) => {
    rows.value = rows.value.map((row, position) =>
      position === index ? { ...row, ...patch } : row,
    );
  };

  const save = async () => {
    busy.value = true;
    error.value = "";
    notice.value = "";
    try {
      const result = await api.saveSchema(rows.value);
      rows.value = result.properties;
      const changed = result.migration.reduce(
        (total, item) => total + item.changed,
        0,
      );
      notice.value = changed
        ? `Saved; migrated ${changed} note${changed === 1 ? "" : "s"}.`
        : "Schema saved.";
      pushToast(notice.value);
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = false;
    }
  };

  return (
    <section class="section">
      <h2>Typed properties</h2>
      <p class="muted">
        Define the fields a note can use. Scope is optional; leave it empty for
        the whole vault or set a folder such as <code>projects</code>.
      </p>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {notice.value ? <p class="muted">{notice.value}</p> : null}
      {!loaded.value ? (
        <p class="muted">Loading…</p>
      ) : rows.value.length === 0 ? (
        <p class="muted">No typed properties yet.</p>
      ) : (
        rows.value.map((row, index) => (
          <div class="toolbar" key={`${index}-${row.name}`}>
            <input
              value={row.name}
              placeholder="name"
              aria-label="Property name"
              onInput={(event) => {
                update(index, {
                  name: (event.currentTarget as HTMLInputElement).value,
                });
              }}
            />
            <select
              value={row.type}
              aria-label="Property type"
              onChange={(event) => {
                update(index, {
                  type: (event.currentTarget as HTMLSelectElement)
                    .value as PropertyType,
                });
              }}
            >
              {TYPES.map((type) => (
                <option value={type} key={type}>
                  {type}
                </option>
              ))}
            </select>
            <input
              value={row.scope}
              placeholder="scope (optional)"
              aria-label="Property scope"
              onInput={(event) => {
                update(index, {
                  scope: (event.currentTarget as HTMLInputElement).value,
                });
              }}
            />
            {row.type === "select" || row.type === "multi-select" ? (
              <input
                value={row.options.join(", ")}
                placeholder="options, comma separated"
                aria-label="Property options"
                onInput={(event) => {
                  update(index, {
                    options: (event.currentTarget as HTMLInputElement).value
                      .split(",")
                      .map((option) => option.trim())
                      .filter(Boolean),
                  });
                }}
              />
            ) : null}
            <button
              class="chip"
              type="button"
              onClick={() => {
                rows.value = rows.value.filter(
                  (_item, position) => position !== index,
                );
              }}
            >
              Remove
            </button>
          </div>
        ))
      )}
      <div class="toolbar">
        <button
          class="button ghost"
          type="button"
          onClick={() => {
            rows.value = [...rows.value, { ...EMPTY, options: [] }];
          }}
        >
          Add property
        </button>
        <button
          class="button"
          type="button"
          disabled={busy.value}
          onClick={() => void save()}
        >
          {busy.value ? "Saving…" : "Save schema"}
        </button>
      </div>
    </section>
  );
}
