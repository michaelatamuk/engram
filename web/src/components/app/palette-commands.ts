import { api } from "../../api/client";
import {
  captureOpen,
  navigate,
  pushToast,
  toggleTheme,
} from "../../store";

export type Item = {
  label: string;
  detail?: string;
  run: () => void;
};

export const ACTIONS: Item[] = [
  {
    label: "Quick capture",
    detail: "Ctrl+Shift+N",
    run: () => {
      captureOpen.value = true;
    },
  },
  { label: "Go to Today", run: () => navigate({ name: "digest" }) },
  {
    label: "Go to Highlights",
    run: () => navigate({ name: "highlights" }),
  },
  { label: "Go to Tags", run: () => navigate({ name: "tags" }) },
  {
    label: "Go to Timeline",
    run: () => navigate({ name: "timeline", tag: "" }),
  },
  { label: "Go to Graph", run: () => navigate({ name: "graph", path: "" }) },
  {
    label: "Open today's note",
    run: () => {
      api
        .daily()
        .then((result) => navigate({ name: "note", path: result.path }))
        .catch((cause: unknown) =>
          pushToast(cause instanceof Error ? cause.message : String(cause)),
        );
    },
  },
  {
    label: "Open search results",
    run: () => navigate({ name: "search", q: "" }),
  },
  { label: "Open settings", run: () => navigate({ name: "settings" }) },
  { label: "Toggle theme", run: toggleTheme },
  {
    label: "Reindex the vault",
    run: () => {
      api
        .reindex()
        .then(() => pushToast("Reindex started"))
        .catch((cause: unknown) =>
          pushToast(cause instanceof Error ? cause.message : String(cause)),
        );
    },
  },
];

export function matches(label: string, query: string): boolean {
  if (!query) return true;
  const haystack = label.toLowerCase();
  const needle = query.toLowerCase().trim();
  let position = 0;
  for (const character of needle) {
    position = haystack.indexOf(character, position);
    if (position === -1) return false;
    position += 1;
  }
  return true;
}
