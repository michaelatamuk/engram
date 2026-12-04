import { navigate } from "../../store";

export function display(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}

export function noteTitle(path: string): string {
  const name = path.split("/").pop() ?? path;
  return name.replace(/\.md$/i, "");
}

export function NoteLink({
  path,
  class: className,
  label,
}: {
  path: string;
  class?: string;
  label?: string;
}) {
  return (
    <a
      class={className}
      title={path}
      href={`/note?path=${encodeURIComponent(path)}`}
      onClick={(event) => {
        event.preventDefault();
        navigate({ name: "note", path });
      }}
    >
      {label ?? path}
    </a>
  );
}
