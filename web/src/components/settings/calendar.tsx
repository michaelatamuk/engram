import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../../api/client";
import { pushToast } from "../../store";

export function CalendarPanel() {
  const busy = useSignal("");
  const error = useSignal("");
  const enabled = useSignal(false);
  const created = useSignal("");
  const feedUrl = useSignal("");

  useEffect(() => {
    void (async () => {
      try {
        const status = await api.feedStatus();
        enabled.value = status.enabled;
        created.value = status.created;
      } catch (cause) {
        error.value = cause instanceof Error ? cause.message : String(cause);
      }
    })();
  }, []);

  const download = async () => {
    busy.value = "download";
    try {
      const result = await api.downloadCalendar();
      const url = URL.createObjectURL(result.blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = result.filename;
      anchor.click();
      URL.revokeObjectURL(url);
      pushToast("Calendar downloaded");
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const createFeed = async () => {
    busy.value = "feed";
    try {
      const result = await api.createFeed();
      enabled.value = true;
      created.value = result.created;
      feedUrl.value = `${window.location.origin}${result.path}?token=${encodeURIComponent(result.token)}`;
      pushToast("Feed link created");
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const revokeFeed = async () => {
    if (!window.confirm("Revoke the calendar feed link? Subscribers stop updating.")) {
      return;
    }
    busy.value = "revoke";
    try {
      await api.revokeFeed();
      enabled.value = false;
      created.value = "";
      feedUrl.value = "";
      pushToast("Feed link revoked");
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = "";
    }
  };

  const copyFeed = async () => {
    try {
      await navigator.clipboard.writeText(feedUrl.value);
      pushToast("Feed URL copied");
    } catch {
      error.value = "Could not copy; select the URL manually.";
    }
  };

  return (
    <section class="section">
      <h2>Calendar</h2>
      <p class="muted">
        Export open tasks with `@due` dates and annual memory reminders as an
        iCalendar feed. Calendar apps cannot send Basic auth, so create a
        private link for subscribing, or download a copy.
      </p>
      <div class="toolbar">
        <button
          class="button"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void download()}
        >
          {busy.value === "download" ? "Preparing…" : "Download .ics"}
        </button>
        <button
          class="button ghost"
          type="button"
          disabled={busy.value !== ""}
          onClick={() => void createFeed()}
        >
          {busy.value === "feed"
            ? "Creating…"
            : enabled.value
              ? "Rotate feed link"
              : "Create feed link"}
        </button>
        {enabled.value ? (
          <button
            class="button ghost"
            type="button"
            disabled={busy.value !== ""}
            onClick={() => void revokeFeed()}
          >
            {busy.value === "revoke" ? "Revoking…" : "Revoke feed link"}
          </button>
        ) : null}
      </div>
      {enabled.value ? (
        <p class="muted">
          Feed link active{created.value ? ` since ${created.value.slice(0, 10)}` : ""}.
          {feedUrl.value
            ? " Copy it now; the token is shown once."
            : " Rotate it to get the URL again."}
        </p>
      ) : (
        <p class="muted">No feed link yet.</p>
      )}
      {feedUrl.value ? (
        <div class="toolbar">
          <input
            readonly
            value={feedUrl.value}
            aria-label="Calendar feed URL"
            onFocus={(event) => event.currentTarget.select()}
          />
          <button
            class="button ghost"
            type="button"
            onClick={() => void copyFeed()}
          >
            Copy URL
          </button>
        </div>
      ) : null}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </section>
  );
}
