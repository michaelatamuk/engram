import type { Signal } from "@preact/signals";

import type { Highlight, NoteResponse, PdfPage } from "../../api/types";
import type { PdfSelection } from "../../components/reader/pdf/reader";

export type ReaderRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type ReaderData = {
  note: Signal<NoteResponse | null>;
  highlights: Signal<Highlight[]>;
  pages: Signal<PdfPage[]>;
  error: Signal<string>;
  progress: Signal<number>;
  savedAs: Signal<string>;
  pdfFallback: Signal<string>;
};

export type ReaderSelectionState = {
  picked: Signal<string>;
  pickedPage: Signal<number | null>;
  pickedStart: Signal<number | null>;
  pickedEnd: Signal<number | null>;
  pickedRects: Signal<ReaderRect[]>;
  comment: Signal<string>;
  commentOpen: Signal<boolean>;
};

export type ReaderSelection = ReaderSelectionState & {
  selectText: (page: number | null, text: string, element: HTMLElement) => void;
  selectPdf: (selection: PdfSelection) => void;
};

export type ReaderActions = {
  saveHighlight: () => void;
  updateStatus: (status: "unread" | "reading" | "done") => Promise<void>;
  makeNote: (item: Highlight) => Promise<void>;
  schedule: (item: Highlight) => Promise<void>;
};

export type ReaderController = ReaderData & ReaderSelection & ReaderActions;
