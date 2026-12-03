import type { NoteResponse } from "../../api/types";
import { request } from "./storage";

const memoryNotes = new Map<string, NoteResponse>();

export async function cacheNote(note: NoteResponse): Promise<void> {
  memoryNotes.set(note.path, note);
  await request("notes", "readwrite", (s) =>
    s.put({ path: note.path, note, savedAt: Date.now() }),
  );
}

export async function cachedNote(path: string): Promise<NoteResponse | null> {
  const local = memoryNotes.get(path);
  if (local) return local;
  const row = await request<{ note: NoteResponse }>("notes", "readonly", (s) =>
    s.get(path),
  );
  return row?.note ?? null;
}

export async function clearCachedNotes(): Promise<void> {
  memoryNotes.clear();
  await request("notes", "readwrite", (s) => s.clear());
}
