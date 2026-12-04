import type { GraphEdge } from "../../api/types";
import type { Placement } from "../../lib/graph-layout";
import { SIZE } from "../../lib/graph-layout";
import { navigate } from "../../store";

export function GraphCanvas({
  points,
  placements,
  edges,
  path,
  degree,
}: {
  points: Map<string, { x: number; y: number }>;
  placements: Placement[];
  edges: GraphEdge[];
  path: string;
  degree: Map<string, number>;
}) {
  const labelCounts = new Map<string, number>();
  const baseLabels = new Map<string, string>();
  for (const item of placements) {
    const base =
      item.path.split("/").pop()?.replace(/\.md$/i, "") ?? item.path;
    baseLabels.set(item.path, base);
    labelCounts.set(base, (labelCounts.get(base) ?? 0) + 1);
  }
  const labelFor = (path: string) => {
    const base = baseLabels.get(path) ?? path;
    if ((labelCounts.get(base) ?? 0) <= 1) return base;
    return path.replace(/\.md$/i, "");
  };

  return (
    <svg
      viewBox={`0 0 ${SIZE} ${SIZE}`}
      class="graph"
      role="img"
      aria-label="Links between notes"
    >
      {edges.map((edge, index) => {
        const a = points.get(edge.source);
        const b = points.get(edge.target);
        if (!a || !b) return null;
        return (
          <line
            key={index}
            class={
              edge.source === path || edge.target === path
                ? "edge active"
                : "edge"
            }
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
          />
        );
      })}
      {placements.map((item) => {
        const point = points.get(item.path);
        if (!point) return null;
        const connections = degree.get(item.path) ?? 0;
        return (
          // biome-ignore lint/a11y/useSemanticElements: SVG nodes cannot be native button elements.
          <circle
            key={item.path}
            cx={point.x}
            cy={point.y}
            r={
              item.path === path
                ? 11
                : 5 + Math.min(connections, 6) * 1.15
            }
            class={item.path === path ? "node center" : "node"}
            role="button"
            tabIndex={0}
            aria-label={item.path}
            onClick={() => navigate({ name: "note", path: item.path })}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                navigate({ name: "note", path: item.path });
              }
            }}
          >
            <title>{item.path}</title>
          </circle>
        );
      })}
      {placements.length <= 30
        ? placements.map((item) => {
            const point = points.get(item.path);
            if (!point) return null;
            const label = labelFor(item.path);
            return (
              <text
                key={`label-${item.path}`}
                x={point.x}
                y={
                  point.y +
                  (item.path === path
                    ? 25
                    : 8 + Math.min(degree.get(item.path) ?? 0, 6) * 1.15 + 11)
                }
                text-anchor="middle"
                class={
                  item.path === path
                    ? "node-label selected"
                    : (degree.get(item.path) ?? 0) >= 4
                      ? "node-label hub"
                      : "node-label"
                }
              >
                {label}
              </text>
            );
          })
        : null}
    </svg>
  );
}
