import type { Signal } from "@preact/signals";

import type {
  Highlight,
  LinksResponse,
  NoteProperties,
  NoteResponse,
  RelatedHit,
  Stats,
} from "../../api/types";
import type { QueueItem, SyncState } from "../../lib/offline";

export type NoteMode = "view" | "edit" | "rename";

export type NoteSignals = {
  note: Signal<NoteResponse | null>;
  links: Signal<LinksResponse>;
  related: Signal<RelatedHit[]>;
  draft: Signal<string>;
  mode: Signal<NoteMode>;
  conflict: Signal<boolean>;
  error: Signal<string>;
  newName: Signal<string>;
  confirming: Signal<boolean>;
  vault: Signal<Stats | null>;
  tagInput: Signal<string>;
};

export type NoteActions = {
  save: () => Promise<void>;
  resolveQueued: (choice: "mine" | "theirs" | "both") => Promise<void>;
  remove: () => Promise<void>;
  download: (format: "md" | "html") => Promise<void>;
  rename: () => Promise<void>;
};

export type NoteController = NoteSignals &
  NoteActions & {
    highlights: Signal<Highlight[]>;
    picked: Signal<string>;
    comment: Signal<string>;
    props: Signal<NoteProperties>;
    propDrafts: Signal<Record<string, string>>;
    propChecked: Signal<Record<string, boolean>>;
    offlineCopy: Signal<boolean>;
    queued: Signal<QueueItem | null>;
    status: () => SyncState;
    addHighlight: () => Promise<void>;
    dropHighlight: (id: number) => Promise<void>;
    saveProperty: (name: string, kind: string, raw: string) => Promise<void>;
  };
