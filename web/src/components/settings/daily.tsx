import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import { navigate, pushToast } from "../../store";

export function DailyPanel() {
  const content = useSignal("");
  const busy = useSignal("");
  const error = useSignal("");
  const notice = useSignal("");

  useEffect(() => {
    api
      .template("daily")
      .then((data) => {
        content.value = data.content;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });
  }, []);

  const save = async () => {
    busy.value = "save";
    error.value = "";
    notice.value = "";
    try {
      const result = await api.saveTemplate("daily", content.value);
      content.value = result.content;
      notice.value = "Daily template saved.";
      pushToast(notice.value);
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const openToday = async () => {
    busy.value = "today";
    try {
      const result = await api.daily();
      navigate({ name: "note", path: result.path });
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  return (
    <section class="section">
      <h2>Daily note</h2>
      <p class="muted">
        The template supports <code>{"{{date}}"}</code> and{" "}
        <code>{"{{weekday}}"}</code>. Today creates the note only once.
      </p>
      <textarea
        class="editor"
        value={content.value}
        aria-label="Daily note template"
        onInput={(event) => {
          content.value = (event.currentTarget as HTMLTextAreaElement).value;
        }}
      />
      <div class="toolbar">
        <button
          class="button"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void save()}
        >
          {busy.value === "save" ? "Saving…" : "Save template"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void openToday()}
        >
          {busy.value === "today" ? "Opening…" : "Open today"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
      {notice.value ? <p class="muted">{notice.value}</p> : null}
    </section>
  );
}
