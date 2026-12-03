import type { NoteResponse } from "../../../api/types";
import { headings, type NoteController } from "../../../hooks/use-note";
import { navigate } from "../../../store";

export function NoteLinks({
  path,
  current,
  controller,
}: {
  path: string;
  current: NoteResponse;
  controller: Pick<NoteController, "links" | "related">;
}) {
  const { links, related } = controller;

  return (
    <>
      <div class="panel" style="margin-top:16px">
        <h2>Link explorer</h2>
        <p>
          <a
            href={`/graph?path=${encodeURIComponent(path)}`}
            onClick={(event) => {
              event.preventDefault();
              navigate({ name: "graph", path });
            }}
          >
            Explore the neighbourhood
          </a>
        </p>
      </div>

      {headings(current.text).length > 0 ? (
        <div class="panel">
          <h2>Contents</h2>
          <ul>
            {headings(current.text).map((heading) => (
              <li key={heading}>{heading}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div class="panel" style="margin-top:16px">
        <h2>Links</h2>
        {links.value.backlinks.length === 0 && links.value.outgoing.length === 0 ? (
          <p class="muted">No links yet.</p>
        ) : (
          <ul>
            {links.value.backlinks.map((link) => (
              <li key={`in-${link.src}`}>← {link.src}</li>
            ))}
            {links.value.outgoing.map((link) => (
              <li key={`out-${link.dst}`} class="muted">
                → {link.dst}
              </li>
            ))}
          </ul>
        )}
      </div>

      <div class="panel" style="margin-top:16px">
        <h2>Related</h2>
        {related.value.length === 0 ? (
          <p class="muted">Nothing related yet.</p>
        ) : (
          related.value.map((item) => (
            <p key={item.path}>
              <a
                href={`/note?path=${encodeURIComponent(item.path)}`}
                onClick={(event) => {
                  event.preventDefault();
                  navigate({ name: "note", path: item.path });
                }}
              >
                {item.path}
              </a>
              <br />
              <span class="muted">
                {item.score.toFixed(3)} · {item.reason}
              </span>
            </p>
          ))
        )}
      </div>
    </>
  );
}
