import type { ComponentType } from "preact";
import { useEffect, useState } from "preact/hooks";

/**
 * The graph view is code-split: its layout code is only fetched when the route
 * is first opened (S9.8).
 */
export function GraphLazy({ path }: { path: string }) {
  const [View, setView] = useState<ComponentType<{ path: string }> | null>(null);

  useEffect(() => {
    let alive = true;
    import("./graph").then((module) => {
      if (alive) setView(() => module.GraphView);
    });
    return () => {
      alive = false;
    };
  }, []);

  if (!View) return <div class="skeleton" />;
  return <View path={path} />;
}
