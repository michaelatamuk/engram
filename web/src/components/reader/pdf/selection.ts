import type { PdfRect, PdfSelection } from "./shared";

export function normalized(value: string): string {
  return value.replace(/\s+/g, " ").trim();
}

export function readSelection(
  selection: Selection | null,
  frameElement: HTMLElement | null,
  pageText: string,
  pageNumber: number,
): PdfSelection | null {
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) {
    return null;
  }
  if (!frameElement) return null;
  const quote = normalized(selection.toString());
  if (!quote) return null;

  const base = frameElement.getBoundingClientRect();
  if (base.width === 0 || base.height === 0) return null;
  const rects: PdfRect[] = [];
  for (const client of selection.getRangeAt(0).getClientRects()) {
    const left = Math.max(client.left, base.left);
    const right = Math.min(client.right, base.right);
    const top = Math.max(client.top, base.top);
    const bottom = Math.min(client.bottom, base.bottom);
    if (right - left < 1 || bottom - top < 1) continue;
    rects.push({
      x: (left - base.left) / base.width,
      y: (top - base.top) / base.height,
      width: (right - left) / base.width,
      height: (bottom - top) / base.height,
    });
  }
  if (rects.length === 0) return null;

  const haystack = normalized(pageText);
  const start = haystack.indexOf(quote);
  return {
    quote,
    page: pageNumber,
    start: Math.max(start, 0),
    end: start < 0 ? quote.length : start + quote.length,
    rects,
  };
}
