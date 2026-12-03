import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { GraphEdge, GraphResponse } from "../api/types";
import { navigate } from "../store";

const SIZE = 640;

type Placement = { path: string; depth: number };

function ring(placements: Placement[]): {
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

export function GraphView({ path }: { path: string }) {
  const data = useSignal<GraphResponse | null>(null);
  const placements = useSignal<Placement[]>([]);
  const edges = useSignal<GraphEdge[]>([]);
  const error = useSignal("");

  useEffect(() => {
    let cancelled = false;
    data.value = null;
    error.value = "";

    if (path) {
      api
        .neighbourhood(path)
        .then((result) => {
          if (cancelled) return;
          placements.value = result.nodes;
          edges.value = result.edges;
          data.value = {
            disabled: result.disabled,
            nodes: result.nodes.map((node) => node.path),
            edges: result.edges,
          };
        })
        .catch((cause: unknown) => {
          if (!cancelled) {
            error.value = cause instanceof Error ? cause.message : String(cause);
          }
        });
      return () => {
        cancelled = true;
      };
    }

    api
      .graph()
      .then((graph) => {
        if (cancelled) return;
        placements.value = graph.nodes.map((node) => ({ path: node, depth: 1 }));
        edges.value = graph.edges;
        data.value = graph;
      })
      .catch((cause: unknown) => {
        if (!cancelled) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [path]);

  if (error.value) {
    return <p class="muted">{error.value}</p>;
  }

  if (!data.value) {
    return <div class="skeleton" />;
  }

  if (data.value.disabled) {
    return (
      <div class="empty">
        The graph is disabled. Start the server without <code>ENGRAM_GRAPH=off</code>.
      </div>
    );
  }

  const { points } = ring(placements.value);
  const neighbours = path ? data.value.nodes : [];

  return (
    <div>
      <h1>{path ? "Link explorer" : "Graph"}</h1>
      <p class="muted">
        {path ? `Around ${path} · ` : ""}
        {data.value.nodes.length} notes · {edges.value.length} links · click a dot
        to open
      </p>

      <div class="explorer">
        <svg
          viewBox={`0 0 ${SIZE} ${SIZE}`}
          class="graph"
          role="img"
          aria-label="Links between notes"
        >
          {edges.value.map((edge, index) => {
            const a = points.get(edge.source);
            const b = points.get(edge.target);
            if (!a || !b) return null;
            return <line key={index} x1={a.x} y1={a.y} x2={b.x} y2={b.y} />;
          })}
          {placements.value.map((item) => {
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

        {path ? (
          <div class="panel">
            <h2>Neighbourhood</h2>
            <ul>
              {neighbours.slice(0, 60).map((item) => (
                <li key={item}>
                  <a
                    href={`/note?path=${encodeURIComponent(item)}`}
                    onClick={(event) => {
                      event.preventDefault();
                      navigate({ name: "note", path: item });
                    }}
                  >
                    {item}
                  </a>
                </li>
              ))}
            </ul>
            <p class="muted" style="margin-top:8px">
              <a
                href="/graph"
                onClick={(event) => {
                  event.preventDefault();
                  navigate({ name: "graph", path: "" });
                }}
              >
                See the whole graph
              </a>
            </p>
          </div>
        ) : null}
      </div>
    </div>
  );
}
