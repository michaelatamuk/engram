import { navigate, route } from "../../store";

const TABS = [
  { label: "All notes", name: "notes" },
  { label: "Highlights", name: "highlights" },
  { label: "Tags", name: "tags" },
  { label: "Timeline", name: "timeline" },
  { label: "Graph", name: "graph" },
] as const;

export function BrowseTabs() {
  const current = route.value.name;

  return (
    <nav class="browse-tabs" aria-label="Notes views">
      {TABS.map((tab) => (
        <button
          key={tab.name}
          type="button"
          class={current === tab.name ? "browse-tab on" : "browse-tab"}
          aria-current={current === tab.name ? "page" : undefined}
          onClick={() => {
            if (tab.name === "notes") {
              navigate({ name: "notes", where: "", sort: "path" });
            } else if (tab.name === "timeline") {
              navigate({ name: "timeline", tag: "" });
            } else if (tab.name === "graph") {
              navigate({ name: "graph", path: "" });
            } else {
              navigate({ name: tab.name });
            }
          }}
        >
          {tab.label}
        </button>
      ))}
    </nav>
  );
}
