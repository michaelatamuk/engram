import { pushToast } from "../../store";

export function BookmarkletPanel() {
  const origin =
    typeof window === "undefined" ? "http://127.0.0.1:7843" : window.location.origin;
  const code =
    `javascript:(()=>{const u=encodeURIComponent(location.href);` +
    `const t=encodeURIComponent(document.title);` +
    `const s=encodeURIComponent(window.getSelection().toString());` +
    `window.open('${origin}/capture?url='+u+'&title='+t+'&text='+s,'_blank')})()`;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      pushToast("Bookmarklet copied");
    } catch {
      pushToast("Copy the code below");
    }
  };

  return (
    <section class="section">
      <h2>Browser capture</h2>
      <p class="muted">
        Drag this link to your bookmarks bar. On any page, click it to open
        engram with the URL and selected text already filled in.
      </p>
      <div class="toolbar">
        <a
          class="button ghost"
          href={code}
          onClick={(event) => {
            event.preventDefault();
            void copy();
          }}
        >
          Capture to engram
        </a>
        <button class="button ghost" type="button" onClick={() => void copy()}>
          Copy bookmarklet
        </button>
      </div>
      <p class="muted">
        <code>{code}</code>
      </p>
    </section>
  );
}
