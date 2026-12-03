export const SIZE = 640;

export type Placement = { path: string; depth: number };

export function ring(placements: Placement[]): {
  points: Map<string, { x: number; y: number }>;
} {
  const points = new Map<string, { x: number; y: number }>();
  const byDepth = new Map<number, string[]>();
  for (const item of placements) {
    const list = byDepth.get(item.depth) ?? [];
    list.push(item.path);
    byDepth.set(item.depth, list);
  }

  const maxDepth = Math.max(...byDepth.keys(), 0);
  const step = maxDepth === 0 ? 0 : SIZE / 2 / (maxDepth + 1);
  for (const [depth, paths] of byDepth) {
    const radius = step * depth;
    paths.forEach((path, index) => {
      const angle = (2 * Math.PI * index) / Math.max(paths.length, 1) - Math.PI / 2;
      points.set(path, {
        x: SIZE / 2 + radius * Math.cos(angle),
        y: SIZE / 2 + radius * Math.sin(angle),
      });
    });
  }
  return { points };
}
