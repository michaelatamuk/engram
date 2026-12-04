import { navigate } from "../../store";
import { noteTitle } from "../notes/shared";

export function Section({
  title,
  children,
}: {
  title: string;
  children: unknown;
}) {
  return (
    <section class="section">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function link(path: string) {
  return (
    <a
      href={`/note?path=${encodeURIComponent(path)}`}
      title={path}
      onClick={(event) => {
        event.preventDefault();
        navigate({ name: "note", path });
      }}
    >
      {noteTitle(path)}
    </a>
  );
}
