import { useSignal } from "@preact/signals";

import { api } from "../../api/client";
import type { EmailPull } from "../../api/endpoints/email";
import { pushToast } from "../../store";

export function EmailPanel() {
  const busy = useSignal(false);
  const error = useSignal("");
  const result = useSignal<EmailPull | null>(null);

  const pull = async () => {
    busy.value = true;
    try {
      result.value = await api.pullEmail();
      pushToast(`Imported ${result.value.imported} messages`);
      error.value = "";
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause);
    } finally {
      busy.value = false;
    }
  };

  return (
    <section class="section">
      <h2>Email</h2>
      <p class="muted">
        Pull the newest messages from your IMAP folder into
        <code>inbox/email/</code>. Configure the server, user, app password and
        folder under Settings → Email. Messages are deduplicated by Message-ID,
        so pulling again is safe.
      </p>
      <div class="toolbar">
        <button
          class="button"
          type="button"
          disabled={busy.value}
          onClick={() => void pull()}
        >
          {busy.value ? "Pulling…" : "Pull email now"}
        </button>
      </div>
      {result.value ? (
        <p class="muted">
          Checked {result.value.checked} · imported {result.value.imported} ·
          skipped {result.value.skipped} · meetings {result.value.meetings} ·
          attachments {result.value.attachments}
        </p>
      ) : null}
      {error.value ? <p class="panel warning">{error.value}</p> : null}
    </section>
  );
}
