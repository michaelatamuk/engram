import type { Highlight } from "../../../api/types";
import type { PdfRect } from "./shared";

function rectOf(value: Record<string, unknown>): PdfRect | null {
  const x = Number(value.x);
  const y = Number(value.y);
  const width = Number(value.width);
  const height = Number(value.height);
  if (![x, y, width, height].every(Number.isFinite)) return null;
  if (width <= 0 || height <= 0) return null;
  return { x, y, width, height };
}

function rectStyle(rect: PdfRect): string {
  const percent = (value: number) => `${(value * 100).toFixed(3)}%`;
  return `left:${percent(rect.x)};top:${percent(rect.y)};width:${percent(
    rect.width,
  )};height:${percent(rect.height)}`;
}

export function PdfOverlay({
  pageNumber,
  highlights,
}: {
  pageNumber: number;
  highlights: Highlight[];
}) {
  const visible = highlights.filter(
    (item) =>
      item.page === pageNumber &&
      Array.isArray(item.rects) &&
      item.rects.length > 0,
  );

  return (
    <>
      {visible.map((item) => (
        <div class="pdf-highlight-layer" key={item.id} aria-hidden="true">
          {item.rects.map((raw, index) => {
            const rect = rectOf(raw);
            if (!rect) return null;
            return (
              <span
                class={`pdf-highlight ${item.color}`}
                key={`${item.id}-${index}`}
                style={rectStyle(rect)}
                title={item.comment || item.quote}
              />
            );
          })}
        </div>
      ))}
    </>
  );
}
