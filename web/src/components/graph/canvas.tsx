import type { GraphEdge } from "../../api/types";
import type { Placement } from "../../lib/graph-layout";
import { SIZE } from "../../lib/graph-layout";
import { navigate } from "../../store";

export function GraphCanvas({
  points,
  placements,
  edges,
  path,
}: {
  points: Map<string, { x: number; y: number }>;
  placements: Placement[];
  edges: GraphEdge[];
  path: string;
}) {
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
        return <line key={index} x1={a.x} y1={a.y} x2={b.x} y2={b.y} />;
      })}
      {placements.map((item) => {
        const point = points.get(item.path);
        if (!point) return null;
        return (
          // biome-ignore lint/a11y/useSemanticElements: SVG nodes cannot be native button elements.
          <circle
            key={item.path}
            cx={point.x}
            cy={point.y}
            r={item.path === path ? 10 : 7}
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
    </svg>
  );
}
