import { navigate } from "../../store";

export function display(value: string | string[] | undefined): string {
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}

export function NoteLink({
  path,
  class: className,
}: {
  path: string;
  class?: string;
}) {
  return (
    <a
      class={className}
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
