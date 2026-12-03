export type PdfRect = {
  x: number;
  y: number;
  width: number;
  height: number;
};

export type PdfSelection = {
  quote: string;
  page: number;
  start: number;
  end: number;
  rects: PdfRect[];
};

export type PdfModule = typeof import("pdfjs-dist");

export function messageOf(cause: unknown): string {
  return cause instanceof Error ? cause.message : String(cause);
}

export function fileUrl(path: string): string {
  return `/api/file?path=${encodeURIComponent(path)}`;
}
