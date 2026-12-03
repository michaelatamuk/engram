import type { SettingsController } from "../../hooks/settings/use-settings";

export function SettingsHeader({
  controller,
}: {
  controller: SettingsController;
}) {
  const { mode, restartPending } = controller;

  return (
    <>
      <div class="settings-head">
        <h1>Settings</h1>
        <div class="segmented" role="tablist" aria-label="Settings depth">
          <button
            type="button"
            role="tab"
            aria-selected={mode.value === "simple"}
            class={mode.value === "simple" ? "on" : ""}
            onClick={() => {
              mode.value = "simple";
            }}
          >
            Simple
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode.value === "advanced"}
            class={mode.value === "advanced" ? "on" : ""}
            onClick={() => {
              mode.value = "advanced";
            }}
          >
            Advanced
          </button>
        </div>
      </div>

      {restartPending.value.length > 0 ? (
        <div class="panel warning" role="status">
          Restart engram to apply: {restartPending.value.join(", ")}.
        </div>
      ) : null}
    </>
  );
}
