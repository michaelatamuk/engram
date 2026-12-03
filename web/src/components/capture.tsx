import { useSignal } from "@preact/signals";
import { useEffect, useRef } from "preact/hooks";

import { api, csrfToken } from "../api/client";
import {
  enqueueCapture,
  enqueueUrl,
  flushQueue,
  isOfflineError,
  online,
  pendingCount,
} from "../lib/offline";
import { bumpData, captureOpen, navigate, pushToast } from "../store";

type Upload = {
  id: string;
  name: string;
  percent: number;
  state: "uploading" | "done" | "error";
  path?: string;
  kind?: string;
  error?: string;
};

const URL_PATTERN = /^https?:\/\/\S+$/i;

function asTags(value: string): string[] {
  return value
    .split(",")
    .map((tag) => tag.trim().toLowerCase())
    .filter(Boolean);
}

export function CaptureModal() {
  const text = useSignal("");
  const tags = useSignal("");
  const url = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");
  const recording = useSignal(false);
  const recorder = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const cancelled = useRef(false);
  const textArea = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (!captureOpen.value) return;
    text.value = "";
    url.value = "";
    busy.value = "";
    error.value = "";
    textArea.current?.focus();
  }, [captureOpen.value]);

  if (!captureOpen.value) return null;

  const close = () => {
    if (recording.value) {
      cancelled.current = true;
      recorder.current?.stop();
    }
    captureOpen.value = false;
  };

  const saveUrl = async () => {
    const target = url.value.trim() || text.value.trim();
    if (!target) {
      error.value = "Paste a link first.";
      return;
    }
    busy.value = "Reading the page…";
    error.value = "";
    try {
      const result = await api.captureUrl(target, asTags(tags.value));
      if (result.error) {
        error.value = result.error;
        return;
      }
      bumpData();
      pushToast(result.duplicate ? "Already captured" : "Page captured");
      captureOpen.value = false;
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      if (isOfflineError(cause)) {
        await enqueueUrl(target, asTags(tags.value));
        pushToast("Link saved on this device");
        captureOpen.value = false;
        return;
      }
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const saveText = async () => {
    const body = text.value.trim();
    if (!body) {
      error.value = "Write something first.";
      return;
    }
    if (URL_PATTERN.test(body)) {
      url.value = body;
      return saveUrl();
    }
    busy.value = "Saving…";
    error.value = "";
    try {
      const result = await api.saveCapture(body, asTags(tags.value));
      bumpData();
      pushToast("Captured to the inbox");
      captureOpen.value = false;
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      if (isOfflineError(cause)) {
        await enqueueCapture(body, asTags(tags.value));
        pushToast("Saved on this device; it will sync when online");
        captureOpen.value = false;
        return;
      }
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const toggleRecording = async () => {
    if (recording.value) {
      recorder.current?.stop();
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      error.value = "This browser cannot record audio.";
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const media = new MediaRecorder(stream);
      chunks.current = [];
      media.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.current.push(event.data);
      };
      media.onstop = async () => {
        recording.value = false;
        stream.getTracks().forEach((track) => {
          track.stop();
        });
        if (cancelled.current) {
          cancelled.current = false;
          return;
        }
        const blob = new Blob(chunks.current, { type: media.mimeType || "audio/webm" });
        if (blob.size === 0) return;

        busy.value = "Transcribing…";
        error.value = "";
        try {
          const result = await api.transcribe(blob);
          if (result.error) {
            error.value = result.error;
            return;
          }
          bumpData();
          pushToast("Voice note captured");
          captureOpen.value = false;
          if (result.path) navigate({ name: "note", path: result.path });
        } catch (cause) {
          error.value = cause instanceof Error ? cause.message : String(cause);
        } finally {
          busy.value = "";
        }
      };
      recorder.current = media;
      media.start();
      recording.value = true;
    } catch (cause) {
      error.value =
        cause instanceof Error
          ? `Microphone unavailable: ${cause.message}`
          : "Microphone unavailable.";
    }
  };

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
          <button class="chip" type="button" onClick={close}>
            close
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

function uploadFile(file: File, onProgress: (percent: number) => void) {
  return new Promise<{ path?: string; kind?: string; error?: string }>(
    (resolve) => {
      const form = new FormData();
      form.append("file", file, file.name);
      const xhr = new XMLHttpRequest();
      xhr.open("POST", "/api/upload");
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable) {
          onProgress(Math.round((event.loaded / event.total) * 100));
        }
      };
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText) as {
            files?: { path?: string; kind?: string; error?: string }[];
          };
          resolve(data.files?.[0] ?? { error: "the server returned nothing" });
        } catch {
          resolve({ error: "the server returned bad JSON" });
        }
      };
      xhr.onerror = () => resolve({ error: "network error" });
      void csrfToken().then((token) => {
        if (token) xhr.setRequestHeader("X-CSRF-Token", token);
        xhr.send(form);
      });
    },
  );
}

export function DropZone() {
  const depth = useSignal(0);
  const uploads = useSignal<Upload[]>([]);
  const dragging = depth.value > 0;

  useEffect(() => {
    const hasFiles = (event: DragEvent) =>
      Array.from(event.dataTransfer?.types ?? []).includes("Files");

    const enter = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      depth.value += 1;
    };
    const over = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
    };
    const leave = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      depth.value = Math.max(depth.value - 1, 0);
    };
    const drop = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      depth.value = 0;
      const files = Array.from(event.dataTransfer?.files ?? []);
      void run(files);
    };

    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, []);

  async function run(files: File[]) {
    if (!files.length) return;
    const batch = files.slice(0, 20);
    const created: string[] = [];

    for (const file of batch) {
      const id = `${Date.now()}-${Math.random()}`;
      const entry: Upload = {
        id,
        name: file.name,
        percent: 0,
        state: "uploading",
      };
      uploads.value = [...uploads.value, entry].slice(-6);

      const result = await uploadFile(file, (percent) => {
        uploads.value = uploads.value.map((item) =>
          item.id === id ? { ...item, percent } : item,
        );
      });

      uploads.value = uploads.value.map((item) =>
        item.id === id
          ? {
              ...item,
              percent: 100,
              state: result.error ? "error" : "done",
              path: result.path,
              kind: result.kind,
              error: result.error,
            }
          : item,
      );

      if (!result.error && result.kind === "note" && result.path) {
        created.push(result.path);
      }
    }

    bumpData();
    if (created.length === 1) {
      pushToast("Captured one note");
      navigate({ name: "note", path: created[0] ?? "" });
    } else if (created.length > 1) {
      pushToast(`${created.length} notes captured`);
    }
  }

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
            <button
              class="chip"
              type="button"
              onClick={() => {
                uploads.value = [];
              }}
            >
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
