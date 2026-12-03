import { navigate } from "../../store";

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
      onClick={(event) => {
        event.preventDefault();
        navigate({ name: "note", path });
      }}
    >
      {path}
    </a>
  );
}
