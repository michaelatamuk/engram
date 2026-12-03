import type { SettingItem } from "../../api/types";
import type { SettingsController } from "../../hooks/settings/use-settings";

export function SettingsSaveBar({
  controller,
}: {
  controller: SettingsController;
}) {
  const {
    data,
    dirtyKeys,
    error,
    notice,
    impact,
    saving,
    save,
    discard,
  } = controller;

  const changedRestart = dirtyKeys
    .map((key) => data.value?.settings.find((item) => item.key === key))
    .filter((item): item is SettingItem => Boolean(item?.restart));

  return (
    <>
      {error.value ? (
        <div class="panel warning" role="alert">
          {error.value}
        </div>
      ) : null}
      {notice.value ? (
        <p class="muted" role="status">
          {notice.value}
        </p>
      ) : null}

      {impact.value.length > 0 ? (
        <div class="panel impact" role="status">
          <h2>Before you save</h2>
          <ul>
            {impact.value.map((item) => (
              <li key={item.key}>
                <strong>{item.label}:</strong> {item.message}
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {dirtyKeys.length > 0 ? (
        <div class="settings-bar" role="status" aria-live="polite">
          <span>
            {dirtyKeys.length} unsaved{" "}
            {dirtyKeys.length === 1 ? "change" : "changes"}
          </span>
          {changedRestart.length > 0 ? (
            <span class="muted">Restart needed for some changes.</span>
          ) : null}
          <button class="button ghost" type="button" onClick={discard}>
            Discard
          </button>
          <button
            class="button"
            type="button"
            onClick={save}
            disabled={saving.value}
          >
            {saving.value ? "Saving…" : "Save"}
          </button>
        </div>
      ) : null}
    </>
  );
}
