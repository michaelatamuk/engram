import { NoteEditor } from "../components/note/editor";
import { NoteSidebar } from "../components/note/sidebar";
import { useNote } from "../hooks/use-note";

export function NoteView({ path }: { path: string }) {
  const controller = useNote(path);

  if (!path) {
    return <div class="empty">No note selected.</div>;
  }

  if (controller.error.value && !controller.note.value) {
    return (
      <div class="panel">
        <h2>Could not open the note</h2>
        <p class="muted">{controller.error.value}</p>
      </div>
    );
  }

  if (!controller.note.value) {
    return <div class="skeleton" />;
  }

  const current = controller.note.value;

  return (
    <>
      <NoteEditor
        path={path}
        current={current}
        controller={controller}
        status={controller.status()}
      />
      <details class="panel note-inspector">
        <summary>Details</summary>
        <NoteSidebar path={path} current={current} controller={controller} />
      </details>
    </>
  );
}
