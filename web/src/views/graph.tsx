import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { GraphEdge, GraphResponse } from "../api/types";
import { GraphCanvas } from "../components/graph/canvas";
import { NeighbourhoodPanel } from "../components/graph/panel";
import type { Placement } from "../lib/graph-layout";
import { ring } from "../lib/graph-layout";
import { navigate } from "../store";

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

  if (edges.value.length === 0) {
    return (
      <div>
        <h1>{path ? "Link explorer" : "Graph"}</h1>
        <p class="muted">
          {data.value.nodes.length} notes · 0 links
        </p>
        <div class="empty graph-empty">
          <h2>No links yet</h2>
          <p class="muted">
            A graph appears when notes reference each other with
            <code>[[wikilinks]]</code>. This vault has notes but no connections.
          </p>
          <div class="toolbar">
            <button
              class="button"
              type="button"
              onClick={() => navigate({ name: "search", q: "" })}
            >
              Search notes
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() =>
                navigate({ name: "notes", where: "", sort: "path" })
              }
            >
              Open notes
            </button>
          </div>
        </div>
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

      <div class={path ? "explorer" : "explorer solo"}>
        <GraphCanvas
          points={points}
          placements={placements.value}
          edges={edges.value}
          path={path}
        />

        {path ? <NeighbourhoodPanel neighbours={neighbours} /> : null}
      </div>
    </div>
  );
}
