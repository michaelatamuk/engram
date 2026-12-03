export type SavedNoteView = {
  name: string;
  where: string;
  sort: string;
  columns: string[];
};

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
