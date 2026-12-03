import { useDropZone } from "../../hooks/use-drop-zone";
import { navigate } from "../../store";

export function DropZone() {
  const { dragging, uploads, clear } = useDropZone();

  return (
    <>
      {dragging ? (
        <div class="drop-overlay">
          <div class="drop-card">
            <strong>Drop to capture</strong>
            <span class="muted">
              Markdown and text become notes; images and files become attachments.
            </span>
          </div>
        </div>
      ) : null}

      {uploads.value.length > 0 ? (
        <div class="uploads panel">
          <header class="toolbar">
            <strong>Uploads</strong>
            <button class="chip" type="button" onClick={clear}>
              clear
            </button>
          </header>
          {uploads.value.map((item) => (
            <div class="upload" key={item.id}>
              <span class="upload-name">{item.name}</span>
              {item.state === "uploading" ? (
                <span class="bar">
                  <span style={`width:${item.percent}%`} />
                </span>
              ) : item.state === "error" ? (
                <span class="upload-error">{item.error}</span>
              ) : (
                <a
                  href={`/note?path=${encodeURIComponent(item.path ?? "")}`}
                  onClick={(event) => {
                    event.preventDefault();
                    if (item.path) navigate({ name: "note", path: item.path });
                  }}
                >
                  {item.kind === "attachment" ? "attachment" : "note"} ·{" "}
                  {item.path}
                </a>
              )}
            </div>
          ))}
        </div>
      ) : null}
    </>
  );
}
