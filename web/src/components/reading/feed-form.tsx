import type { Signal } from "@preact/signals";

export function FeedForm({
  url,
  busy,
  onSubmit,
}: {
  url: Signal<string>;
  busy: Signal<boolean>;
  onSubmit: () => void;
}) {
  return (
    <div class="panel">
      <h2>Add a feed</h2>
      <div class="toolbar">
        <input
          value={url.value}
          placeholder="https://example.com/feed.xml"
          aria-label="Feed URL"
          onInput={(event) => {
            url.value = (event.currentTarget as HTMLInputElement).value;
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              onSubmit();
            }
          }}
        />
        <button
          class="button"
          type="button"
          disabled={busy.value}
          onClick={onSubmit}
        >
          {busy.value ? "Fetching…" : "Fetch latest"}
        </button>
      </div>
    </div>
  );
}
