import { useReader } from "../hooks/use-reader";
import { ReaderBody } from "../components/reader/body";
import { ReaderHighlights } from "../components/reader/highlights";
import { ReaderToolbar } from "../components/reader/toolbar";

export function ReaderView({ path }: { path: string }) {
  const controller = useReader(path);
  const { error, picked, comment, commentOpen, progress, saveHighlight } =
    controller;

  return (
    <div class="reader-page">
      <div class="reader-progress" aria-hidden="true">
        <span style={`width:${Math.round(progress.value * 100)}%`} />
      </div>

      <ReaderToolbar path={path} controller={controller} />

      {error.value ? (
        <div class="panel warning">
          <h2>Could not read this item</h2>
          <p class="muted">{error.value}</p>
        </div>
      ) : null}

      {picked.value || commentOpen.value ? (
        <div class="panel highlight-bar">
          <blockquote>“{picked.value}”</blockquote>
          <div class="toolbar">
            <input
              class="hl-comment"
              value={comment.value}
              placeholder="Comment (optional)"
              aria-label="Highlight comment"
              onInput={(event) => {
                comment.value = (event.currentTarget as HTMLInputElement).value;
              }}
            />
            <button class="button" type="button" onClick={saveHighlight}>
              Highlight
            </button>
            <button
              class="button ghost"
              type="button"
              onClick={() => {
                picked.value = "";
                commentOpen.value = false;
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}

      <div class="reader-layout">
        <div class="reader-main">
          <ReaderBody path={path} controller={controller} />
        </div>
        <ReaderHighlights controller={controller} />
      </div>
    </div>
  );
}
