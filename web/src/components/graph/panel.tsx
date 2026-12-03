import { navigate } from "../../store";

export function NeighbourhoodPanel({
  neighbours,
}: {
  neighbours: string[];
}) {
  return (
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
  );
}
