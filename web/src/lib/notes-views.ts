import type { NoteRow } from "../api/types";

export type NoteViewMode = "table" | "board" | "calendar";

export type SavedNoteView = {
  name: string;
  where: string;
  sort: string;
  columns: string[];
  mode?: NoteViewMode;
  group?: string;
  date?: string;
};

export type NoteGroup = { name: string; notes: NoteRow[] };

const VIEWS_KEY = "engram-notes-views";
const COLUMNS_KEY = "engram-notes-columns";

function read<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : null;
  } catch {
    return null;
  }
}

export function loadSavedViews(): SavedNoteView[] {
  const value = read<SavedNoteView[]>(VIEWS_KEY);
  if (!Array.isArray(value)) return [];
  return value.filter(
    (item) =>
      item &&
      typeof item.name === "string" &&
      typeof item.where === "string" &&
      typeof item.sort === "string" &&
      Array.isArray(item.columns),
  );
}

export function persistSavedViews(views: SavedNoteView[]): void {
  localStorage.setItem(VIEWS_KEY, JSON.stringify(views));
}

export function loadColumns(): string[] | null {
  const value = read<string[]>(COLUMNS_KEY);
  return Array.isArray(value) ? value.filter((item) => typeof item === "string") : null;
}

export function persistColumns(columns: string[]): void {
  localStorage.setItem(COLUMNS_KEY, JSON.stringify(columns));
}

export function cell(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}

export function dateCell(note: NoteRow, property: string): string {
  return cell(note.values[property]).slice(0, 10) || "No date";
}

export function groupNotes(notes: NoteRow[], property: string): NoteGroup[] {
  const groups = new Map<string, NoteRow[]>();
  for (const note of notes) {
    const name = cell(note.values[property]).trim() || "None";
    groups.set(name, [...(groups.get(name) ?? []), note]);
  }
  return [...groups.entries()]
    .map(([name, items]) => ({ name, notes: items }))
    .sort((left, right) => {
      if (left.name === "None") return 1;
      if (right.name === "None") return -1;
      return left.name.localeCompare(right.name);
    });
}

export function groupByMonth(notes: NoteRow[], property: string): NoteGroup[] {
  const groups = new Map<string, NoteRow[]>();
  for (const note of notes) {
    const raw = cell(note.values[property]).slice(0, 7);
    const name = /^\d{4}-\d{2}$/.test(raw) ? raw : "No date";
    groups.set(name, [...(groups.get(name) ?? []), note]);
  }
  return [...groups.entries()]
    .map(([name, items]) => ({ name, notes: items }))
    .sort((left, right) => {
      if (left.name === "No date") return 1;
      if (right.name === "No date") return -1;
      return right.name.localeCompare(left.name);
    });
}
