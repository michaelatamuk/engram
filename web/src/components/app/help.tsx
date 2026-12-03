import { helpOpen } from "../../store";

export function Help() {
  if (!helpOpen.value) {
    return null;
  }

  return (
    // biome-ignore lint/a11y/noStaticElementInteractions: the overlay is a pointer-only dismiss target; Escape and the dialog buttons close it.
    <div
      class="overlay"
      role="presentation"
      onClick={(event) => {
        if (event.target === event.currentTarget) helpOpen.value = false;
      }}
    >
      <div
        class="palette help"
        role="dialog"
        aria-modal="true"
        aria-label="Keyboard shortcuts"
      >
        <h2>Keyboard</h2>
        <dl>
          <dt>Ctrl / Cmd + K</dt>
          <dd>Command palette</dd>
          <dt>/</dt>
          <dd>Jump to search</dd>
          <dt>Ctrl / Cmd + Shift + N</dt>
          <dd>Quick capture (Alt + N also works)</dd>
          <dt>j / k</dt>
          <dd>Move through results</dd>
          <dt>Enter</dt>
          <dd>Open the selected result</dd>
          <dt>?</dt>
          <dd>This list</dd>
          <dt>Esc</dt>
          <dd>Close</dd>
        </dl>
      </div>
    </div>
  );
}
