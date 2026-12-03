import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { NoteProperties, NoteResponse } from "../api/types";
import { pushToast } from "../store";

export type NotePropertiesController = {
  props: Signal<NoteProperties>;
  propDrafts: Signal<Record<string, string>>;
  propChecked: Signal<Record<string, boolean>>;
  saveProperty: (name: string, kind: string, raw: string) => Promise<void>;
};

export function useNoteProperties(
  path: string,
  note: Signal<NoteResponse | null>,
  draft: Signal<string>,
): NotePropertiesController {
  const props = useSignal<NoteProperties>({ schema: [], values: {} });
  const propDrafts = useSignal<Record<string, string>>({});
  const propChecked = useSignal<Record<string, boolean>>({});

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
    if (!path) return;
    let cancelled = false;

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

  return {
    props,
    propDrafts,
    propChecked,
    saveProperty,
  };
}
