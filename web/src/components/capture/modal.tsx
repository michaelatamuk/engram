import { useCapture } from "../../hooks/use-capture";
import { flushQueue, online, pendingCount } from "../../lib/offline";
import { captureOpen } from "../../store";

export function CaptureModal() {
  const controller = useCapture();

  if (!captureOpen.value) return null;

  const {
    text,
    tags,
    url,
    busy,
    error,
    recording,
    textArea,
    close,
    saveUrl,
    saveText,
    toggleRecording,
  } = controller;

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the backdrop is a pointer-only dismiss target; Escape and the dialog buttons close it.
    <div
      class="modal-backdrop"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <section
        class="modal capture"
        role="dialog"
        aria-modal="true"
        aria-label="Quick capture"
      >
        <header class="modal-head">
          <h1>Quick capture</h1>
          <button class="button ghost" type="button" onClick={close}>
            Close
          </button>
        </header>

        <textarea
          ref={textArea}
          class="capture-text"
          value={text.value}
          placeholder="A thought, a quote, or a link…"
          aria-label="Capture text"
          onInput={(event) => {
            text.value = (event.currentTarget as HTMLTextAreaElement).value;
          }}
          onKeyDown={(event) => {
            if ((event.metaKey || event.ctrlKey) && event.key === "Enter") {
              event.preventDefault();
              void saveText();
            }
          }}
        />

        <div class="toolbar">
          <input
            value={url.value}
            placeholder="or paste a URL to read the page"
            aria-label="Capture a URL"
            onInput={(event) => {
              url.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
          <button
            class="button ghost"
            type="button"
            disabled={Boolean(busy.value)}
            onClick={saveUrl}
          >
            Read page
          </button>
        </div>

        <div class="toolbar">
          <input
            value={tags.value}
            placeholder="tags, comma separated"
            aria-label="Capture tags"
            onInput={(event) => {
              tags.value = (event.currentTarget as HTMLInputElement).value;
            }}
          />
          <button
            class={recording.value ? "button recording" : "button ghost"}
            type="button"
            disabled={Boolean(busy.value)}
            onClick={toggleRecording}
          >
            {recording.value ? "Stop and transcribe" : "Record voice"}
          </button>
        </div>

        {!online.value ? (
          <p class="muted">
            You are offline. Captures stay on this device and are sent when the
            connection returns.
          </p>
        ) : null}
        {pendingCount.value > 0 ? (
          <p class="muted">
            {pendingCount.value} waiting to sync ·{" "}
            <button
              class="chip"
              type="button"
              onClick={() => {
                void flushQueue();
              }}
            >
              try now
            </button>
          </p>
        ) : null}

        {busy.value ? <p class="muted">{busy.value}</p> : null}
        {error.value ? <p class="panel warning">{error.value}</p> : null}

        <footer class="toolbar">
          <button
            class="button"
            type="button"
            disabled={Boolean(busy.value)}
            onClick={saveText}
          >
            Capture
          </button>
          <span class="muted">Ctrl+Shift+N anywhere · Ctrl+Enter saves</span>
        </footer>
      </section>
    </div>
  );
}
