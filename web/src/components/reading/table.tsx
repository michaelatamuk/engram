import type { ReadingItem } from "../../api/types";
import { navigate } from "../../store";

export function LibraryTable({ items }: { items: ReadingItem[] }) {
  return (
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Title</th>
            <th>Type</th>
            <th>Status</th>
            <th>Highlights</th>
            <th>Saved</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.path}>
              <td>
                <a
                  href={`/reader?path=${encodeURIComponent(item.path)}`}
                  onClick={(event) => {
                    event.preventDefault();
                    navigate({ name: "reader", path: item.path });
                  }}
                >
                  {item.title}
                </a>
                {item.author ? (
                  <span class="muted"> · {item.author}</span>
                ) : null}
              </td>
              <td class="muted">{item.source_type}</td>
              <td>
                <span class="chip">{item.status}</span>
              </td>
              <td>{item.highlights}</td>
              <td class="muted">{item.saved.slice(0, 10)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
