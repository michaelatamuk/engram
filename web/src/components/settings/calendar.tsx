import { useSignal } from "@preact/signals";

import { api } from "../../api/client";
import { pushToast } from "../../store";

export function CalendarPanel() {
  const busy = useSignal(false);
  const error = useSignal("");

  const download = async () => {
    busy.value = true;
    try {
      const result = await api.downloadCalendar();
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      URL.revokeObjectURL(url);
      pushToast("Calendar downloaded");
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = false;
    }
  };

  return (
    <section class="section">
      <h2>Calendar</h2>
      <p class="muted">
        Export open tasks with `@due` dates and annual memory reminders as an
        iCalendar feed. Subscribe to <code>/api/calendar.ics</code> from your
        calendar app, or download a copy.
      </p>
      <div class="toolbar">
        <button
          class="button"
          type="button"
          disabled={busy.value}
          onClick={() => void download()}
        >
          {busy.value ? "Preparing…" : "Download .ics"}
        </button>
      </div>
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </section>
  );
}
