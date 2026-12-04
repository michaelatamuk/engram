export const SIZE = 640;

export type Placement = { path: string; depth: number };
export type Edge = { source: string; target: string };

type Point = { x: number; y: number };

/**
 * A deterministic force layout: repulsion between notes, springs along links.
 * It is seeded so the same vault produces the same picture every time.
 */
export function layout(
  placements: Placement[],
  edges: Edge[],
): { points: Map<string, Point>; degree: Map<string, number> } {
  const center = SIZE / 2;
  const points = new Map<string, Point>();
  const degree = new Map<string, number>();
  const pinned = new Set(
    placements.filter((item) => item.depth === 0).map((item) => item.path),
  );

  placements.forEach((item, index) => {
    degree.set(item.path, 0);
    if (pinned.has(item.path)) {
      points.set(item.path, { x: center, y: center });
      return;
    }
    const angle =
      (2 * Math.PI * index) / Math.max(placements.length, 1) +
      Math.sin(index * 7.13) * 0.35;
    const radius = SIZE * 0.24 + Math.sin(index * 3.71) * 54;
    points.set(item.path, {
      x: center + Math.cos(angle) * radius,
      y: center + Math.sin(angle) * radius,
    });
  });

  const links = edges.filter(
    (edge) => points.has(edge.source) && points.has(edge.target),
  );
  for (const edge of links) {
    degree.set(edge.source, (degree.get(edge.source) ?? 0) + 1);
    degree.set(edge.target, (degree.get(edge.target) ?? 0) + 1);
  }

  const count = Math.max(points.size, 2);
  const ideal = Math.sqrt((SIZE * SIZE) / count) * 0.8;
  const iterations = count > 400 ? 0 : count > 200 ? 60 : count > 100 ? 160 : 320;
  let temperature = SIZE / 7;

  for (let step = 0; step < iterations; step += 1) {
    const move = new Map<string, Point>();
    for (const path of points.keys()) move.set(path, { x: 0, y: 0 });

    const list = [...points.entries()];
    for (let i = 0; i < list.length; i += 1) {
      for (let j = i + 1; j < list.length; j += 1) {
        const aEntry = list[i];
        const bEntry = list[j];
        if (!aEntry || !bEntry) continue;
        const [aPath, a] = aEntry;
        const [bPath, b] = bEntry;
        let dx = a.x - b.x;
        let dy = a.y - b.y;
        if (dx === 0 && dy === 0) dx = 0.7;
        const distance = Math.max(1, Math.hypot(dx, dy));
        const force = (ideal * ideal) / distance;
        const fx = (dx / distance) * force;
        const fy = (dy / distance) * force;
        const aMove = move.get(aPath);
        const bMove = move.get(bPath);
        if (aMove) {
          aMove.x += fx;
          aMove.y += fy;
        }
        if (bMove) {
          bMove.x -= fx;
          bMove.y -= fy;
        }
      }
    }

    for (const edge of links) {
      const a = points.get(edge.source);
      const b = points.get(edge.target);
      if (!a || !b) continue;
      const dx = a.x - b.x;
      const dy = a.y - b.y;
      const distance = Math.max(1, Math.hypot(dx, dy));
      const force = (distance * distance) / ideal;
      const fx = (dx / distance) * force;
      const fy = (dy / distance) * force;
      const aMove = move.get(edge.source);
      const bMove = move.get(edge.target);
      if (aMove) {
        aMove.x -= fx;
        aMove.y -= fy;
      }
      if (bMove) {
        bMove.x += fx;
        bMove.y += fy;
      }
    }

    for (const [path, point] of points) {
      const delta = move.get(path);
      if (!delta) continue;
      delta.x += (center - point.x) * 0.012;
      delta.y += (center - point.y) * 0.012;
      if (pinned.has(path)) {
        point.x = center;
        point.y = center;
        continue;
      }
      const length = Math.max(1, Math.hypot(delta.x, delta.y));
      const stepSize = Math.min(length, temperature);
      point.x += (delta.x / length) * stepSize;
      point.y += (delta.y / length) * stepSize;
      point.x = Math.min(SIZE - 34, Math.max(34, point.x));
      point.y = Math.min(SIZE - 34, Math.max(34, point.y));
    }

    temperature *= 0.975;
  }

  const all = [...points.values()];
  if (all.length > 1) {
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const point of all) {
      minX = Math.min(minX, point.x);
      maxX = Math.max(maxX, point.x);
      minY = Math.min(minY, point.y);
      maxY = Math.max(maxY, point.y);
    }
    const spanX = Math.max(1, maxX - minX);
    const spanY = Math.max(1, maxY - minY);
    const scale = Math.min(
      2.4,
      (SIZE - 110) / spanX,
      (SIZE - 110) / spanY,
    );
    const midX = (minX + maxX) / 2;
    const midY = (minY + maxY) / 2;
    for (const point of all) {
      point.x = center + (point.x - midX) * scale;
      point.y = center + (point.y - midY) * scale;
    }

    const pin = [...pinned][0];
    const anchor = pin ? points.get(pin) : undefined;
    if (anchor) {
      const shiftX = center - anchor.x;
      const shiftY = center - anchor.y;
      for (const point of all) {
        point.x = Math.min(SIZE - 34, Math.max(34, point.x + shiftX));
        point.y = Math.min(SIZE - 34, Math.max(34, point.y + shiftY));
      }
    }
  }

  return { points, degree };
}
