export const SIMPLE = [
  "appearance.theme",
  "appearance.text_size",
  "search.results_per_page",
  "answers.model",
  "answers.length",
  "search.smarter_ranking",
  "notes.auto_index",
  "notes.folder",
  "notes.daily_digest",
  "answers.language",
  "notifications.daily",
];

export function display(value: unknown): string {
  if (value === null || value === undefined || value === "") return "empty";
  if (typeof value === "boolean") return value ? "on" : "off";
  return String(value);
}

export function controlId(key: string): string {
  return `setting-${key.replace(/[^a-z0-9]+/g, "-")}`;
}
