import { useNoteActions } from "./note/use-note-actions";
import { useNoteData, useNoteSignals } from "./note/use-note-data";
import type { NoteController } from "./note/types";
import { useNoteHighlights } from "./use-note-highlights";
import { useNoteProperties } from "./use-note-properties";
import { useNoteQueue } from "./use-note-queue";

export { headings, readingMinutes } from "../lib/note-text";
export type { NoteController, NoteMode } from "./note/types";

export function useNote(path: string): NoteController {
  const signals = useNoteSignals();
  const queue = useNoteQueue(path);
  const highlights = useNoteHighlights(path);
  const properties = useNoteProperties(path, signals.note, signals.draft);
  useNoteData(path, signals, queue);
  const actions = useNoteActions(path, signals, queue);

  return {
    note: signals.note,
    links: signals.links,
    related: signals.related,
    draft: signals.draft,
    mode: signals.mode,
    conflict: signals.conflict,
    error: signals.error,
    newName: signals.newName,
    confirming: signals.confirming,
    vault: signals.vault,
    tagInput: signals.tagInput,
    highlights: highlights.highlights,
    picked: highlights.picked,
    comment: highlights.comment,
    props: properties.props,
    propDrafts: properties.propDrafts,
    propChecked: properties.propChecked,
    offlineCopy: queue.offlineCopy,
    queued: queue.queued,
    status: queue.status,
    save: actions.save,
    resolveQueued: actions.resolveQueued,
    remove: actions.remove,
    download: actions.download,
    rename: actions.rename,
    addHighlight: highlights.addHighlight,
    dropHighlight: highlights.dropHighlight,
    saveProperty: properties.saveProperty,
  };
}
