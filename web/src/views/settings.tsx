import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { PropertyDef, Stats } from "../api/types";
import { pushToast, theme, toggleTheme } from "../store";

const TYPES: PropertyDef["type"][] = [
  "text",
  "number",
  "date",
  "select",
  "multi-select",
  "checkbox",
  "url",
  "person",
];

export function SettingsView() {
  const stats = useSignal<Stats | null>(null);
  const busy = useSignal(false);
  const schema = useSignal<PropertyDef[]>([]);
  const saving = useSignal(false);

  useEffect(() => {
    api
      .stats()
      .then((data) => {
        stats.value = data;
      })
      .catch(() => undefined);

    api
      .schema()
      .then((data) => {
        schema.value = data.properties;
      })
      .catch(() => undefined);
  }, []);

  function update(index: number, patch: Partial<PropertyDef>) {
    schema.value = schema.value.map((item, position) =>
      position === index ? { ...item, ...patch } : item,
    );
  }

  async function saveSchema() {
    saving.value = true;
    try {
      const result = await api.saveSchema(schema.value);
      schema.value = result.properties;
      const migrated = result.migration.filter((item) => item.changed > 0);
      pushToast(
        migrated.length
          ? `Saved · migrated ${migrated
              .map((item) => `${item.name} (${item.changed})`)
              .join(", ")}`
          : "Properties saved",
      );
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    } finally {
      saving.value = false;
    }
  }

  async function reindex() {
    busy.value = true;
    try {
      const job = await api.reindex();
      pushToast("Reindex started");

      for (let attempt = 0; attempt < 120; attempt += 1) {
        await new Promise((resolve) => window.setTimeout(resolve, 500));
        const current = await api.job(job.id);
        if (current.status !== "running") {
          pushToast(
            current.status === "done"
              ? `Reindexed: ${current.counters?.chunks ?? 0} passages`
              : `Reindex failed: ${current.error ?? "unknown"}`,
          );
          break;
        }
      }
    } catch (cause) {
      pushToast(cause instanceof Error ? cause.message : String(cause));
    } finally {
      busy.value = false;
    }
  }

  return (
    <div>
      <h1>Settings</h1>

      <section class="section">
        <h2>Appearance</h2>
        <button class="button ghost" type="button" onClick={toggleTheme}>
          Switch to {theme.value === "dark" ? "light" : "dark"} theme
        </button>
      </section>

      <section class="section">
        <h2>Typed properties</h2>
        <p class="muted">
          Properties are front matter fields with a type. Filters and the notes
          list use them, and changing a type migrates existing values.
        </p>

        {schema.value.map((item, index) => (
          <div class="property-row" key={`${item.name}-${index}`}>
            <input
              value={item.name}
              placeholder="name"
              aria-label="Property name"
              onInput={(event) => {
                update(index, {
                  name: (event.currentTarget as HTMLInputElement).value,
                });
              }}
            />
            <select
              value={item.type}
              aria-label="Property type"
              onChange={(event) => {
                update(index, {
                  type: (event.currentTarget as HTMLSelectElement)
                    .value as PropertyDef["type"],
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
              value={item.scope}
              placeholder="folder (or blank)"
              aria-label="Property scope"
              onInput={(event) => {
                update(index, {
                  scope: (event.currentTarget as HTMLInputElement).value,
                });
              }}
            />
            <input
              value={item.options.join(", ")}
              placeholder="options for select"
              aria-label="Options, comma separated"
              onInput={(event) => {
                update(index, {
                  options: (event.currentTarget as HTMLInputElement).value
                    .split(",")
                    .map((option) => option.trim())
                    .filter(Boolean),
                });
              }}
            />
            <button
              class="chip"
              type="button"
              onClick={() => {
                schema.value = schema.value.filter((_, i) => i !== index);
              }}
            >
              remove
            </button>
          </div>
        ))}

        <div class="toolbar" style="margin-top:12px">
          <button
            class="button ghost"
            type="button"
            onClick={() => {
              schema.value = [
                ...schema.value,
                { name: "", type: "text", scope: "", options: [] },
              ];
            }}
          >
            Add a property
          </button>
          <button
            class="button"
            type="button"
            onClick={saveSchema}
            disabled={saving.value}
          >
            {saving.value ? "Saving…" : "Save properties"}
          </button>
        </div>
      </section>

      <section class="section">
        <h2>Index</h2>
        {stats.value ? (
          <ul>
            <li>{stats.value.files} files</li>
            <li>{stats.value.chunks} passages</li>
            <li class="muted">{stats.value.embedder}</li>
            <li class="muted">{stats.value.vault}</li>
          </ul>
        ) : (
          <p class="muted">Loading…</p>
        )}
        <button class="button" type="button" onClick={reindex} disabled={busy.value}>
          {busy.value ? "Reindexing…" : "Reindex now"}
        </button>
      </section>
    </div>
  );
}
