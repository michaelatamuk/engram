import { useSignal } from "@preact/signals";
import DOMPurify from "dompurify";
import { marked } from "marked";
import { useEffect, useRef } from "preact/hooks";

import { api } from "../../api/client";
import {
  addHeadingIds,
  expandBlockAnchors,
  expandWikilinks,
} from "../../lib/wikilinks";
import { navigate } from "../../store";

marked.setOptions({ gfm: true });

/** Markdown to sanitised HTML. Every render goes through DOMPurify. */
export function renderMarkdown(text: string): string {
  const expanded = expandBlockAnchors(expandWikilinks(text));
  const html = marked.parse(expanded, { async: false }) as string;
  const safe = DOMPurify.sanitize(addHeadingIds(html), {
    USE_PROFILES: { html: true },
  });
  // Attachments live in the vault, not in the static bundle.
  const images = safe.replace(
    /src="(attachments\/[^"]+)"/g,
    (_match, path: string) =>
      `src="/api/attachment?path=${encodeURIComponent(path)}"`,
  );
  return images.replace(
    /href="(attachments\/[^"]+)"/g,
    (_match, path: string) =>
      `href="/api/attachment?path=${encodeURIComponent(path)}"`,
  );
}

type MarginNote = { id: number; quote: string; comment: string };

export function Markdown({
  text,
  marginNotes = [],
}: {
  text: string;
  marginNotes?: MarginNote[];
}) {
  const host = useRef<HTMLDivElement>(null);
  const preview = useSignal<{
    path: string;
    title: string;
    body: string;
    x: number;
    y: number;
  } | null>(null);
  const showTimer = useRef<number | undefined>(undefined);
  const hideTimer = useRef<number | undefined>(undefined);
  const bubble = useSignal<{
    quote: string;
    comment: string;
    x: number;
    y: number;
  } | null>(null);

  useEffect(() => {
    const raw = window.location.hash.replace(/^#/, "");
    if (!raw) return;
    const id = decodeURIComponent(raw);
    const target = host.current?.querySelector(
      `#${CSS.escape(id)}`,
    ) as HTMLElement | null;
    target?.scrollIntoView({ block: "start" });
  }, [text]);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    const embeds = Array.from(
      node.querySelectorAll<HTMLElement>("[data-embed-path]"),
    );
    if (embeds.length === 0) return;
    let cancelled = false;

    for (const embed of embeds) {
      const path = embed.dataset.embedPath;
      if (!path) continue;
      void api
        .note(path)
        .then((note) => {
          if (cancelled || !embed.isConnected) return;
          const box = document.createElement("div");
          box.className = "embed";
          const head = document.createElement("div");
          head.className = "embed-head";
          const link = document.createElement("a");
          link.className = "wikilink";
          link.href = `/note?path=${encodeURIComponent(path)}`;
          link.dataset.path = path;
          link.textContent = path.replace(/\.md$/i, "");
          head.append(link);
          const body = document.createElement("div");
          body.className = "markdown embed-body";
          body.innerHTML = renderMarkdown(note.text);
          box.append(head, body);
          embed.replaceWith(box);
        })
        .catch(() => {
          if (cancelled || !embed.isConnected) return;
          const box = document.createElement("div");
          box.className = "embed missing";
          const head = document.createElement("div");
          head.className = "embed-head";
          head.append("Missing note: ");
          const link = document.createElement("a");
          link.className = "wikilink";
          link.href = `/note?path=${encodeURIComponent(path)}`;
          link.dataset.path = path;
          link.textContent = path;
          head.append(link);
          const quote = document.createElement("blockquote");
          quote.textContent = `![[${path}]]`;
          box.append(head, quote);
          embed.replaceWith(box);
        });
    }

    return () => {
      cancelled = true;
    };
  }, [text]);

  useEffect(() => {
    const node = host.current;
    if (!node || marginNotes.length === 0) return;
    bubble.value = null;
    for (const note of marginNotes) {
      const quote = note.quote.trim();
      if (!quote) continue;
      const walker = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      let found: Text | null = null;
      let offset = -1;
      while (walker.nextNode()) {
        const textNode = walker.currentNode as Text;
        const at = (textNode.textContent ?? "").indexOf(quote);
        if (at >= 0) {
          found = textNode;
          offset = at;
          break;
        }
      }
      if (!found) continue;
      const mark = document.createElement("mark");
      mark.className = "margin-highlight";
      const range = document.createRange();
      range.setStart(found, offset);
      range.setEnd(found, offset + quote.length);
      try {
        range.surroundContents(mark);
      } catch {
        continue;
      }
      const pin = document.createElement("button");
      pin.type = "button";
      pin.className = "margin-pin";
      pin.textContent = "•";
      pin.title = note.comment || "Margin note";
      pin.setAttribute(
        "aria-label",
        note.comment ? `Margin note: ${note.comment}` : "Margin note",
      );
      pin.addEventListener("click", () => {
        const rect = pin.getBoundingClientRect();
        bubble.value = {
          quote: note.quote,
          comment: note.comment,
          x: Math.min(rect.left, window.innerWidth - 340),
          y: Math.min(rect.bottom + 8, window.innerHeight - 160),
        };
      });
      mark.after(pin);
    }
  }, [text, marginNotes]);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    let cancelled = false;

    const show = (link: HTMLAnchorElement) => {
      const path = link.dataset.path;
      if (!path) return;
      window.clearTimeout(hideTimer.current);
      window.clearTimeout(showTimer.current);
      showTimer.current = window.setTimeout(() => {
        void api
          .note(path)
          .then((note) => {
            if (cancelled) return;
            const rect = link.getBoundingClientRect();
            const title =
              note.text
                .split("\n")
                .find((line) => line.startsWith("# "))
                ?.replace(/^#\s+/, "") ||
              path.split("/").pop()?.replace(/\.md$/i, "") ||
              path;
            preview.value = {
              path,
              title,
              body: note.text.replace(/^#.*$/gm, "").trim().slice(0, 240),
              x: Math.min(rect.left, window.innerWidth - 340),
              y: Math.min(rect.bottom + 8, window.innerHeight - 180),
            };
          })
          .catch(() => undefined);
      }, 160);
    };
    const hide = () => {
      window.clearTimeout(showTimer.current);
      hideTimer.current = window.setTimeout(() => {
        preview.value = null;
      }, 120);
    };
    const onOver = (event: MouseEvent) => {
      const link = (event.target as HTMLElement).closest(
        "a.wikilink",
      ) as HTMLAnchorElement | null;
      if (link) show(link);
    };
    const onOut = (event: MouseEvent) => {
      const link = (event.target as HTMLElement).closest(
        "a.wikilink",
      ) as HTMLAnchorElement | null;
      if (link) hide();
    };
    const onScroll = () => {
      preview.value = null;
    };
    node.addEventListener("mouseover", onOver);
    node.addEventListener("mouseout", onOut);
    window.addEventListener("scroll", onScroll, true);
    return () => {
      cancelled = true;
      window.clearTimeout(showTimer.current);
      window.clearTimeout(hideTimer.current);
      node.removeEventListener("mouseover", onOver);
      node.removeEventListener("mouseout", onOut);
      window.removeEventListener("scroll", onScroll, true);
    };
  }, []);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    const onClick = (event: MouseEvent) => {
      const link = (event.target as HTMLElement).closest(
        "a.wikilink",
      ) as HTMLAnchorElement | null;
      if (!link) return;
      const path = link.dataset.path;
      if (!path) return;
      event.preventDefault();
      navigate({ name: "note", path });
      const anchor = link.dataset.anchor;
      if (anchor) {
        window.setTimeout(() => {
          window.location.hash = anchor;
        }, 0);
      }
    };
    node.addEventListener("click", onClick);
    return () => node.removeEventListener("click", onClick);
  }, []);

  return (
    <>
      <div
        ref={host}
        class="markdown"
        // Sanitised immediately above; never pass raw input to this prop.
        dangerouslySetInnerHTML={{ __html: renderMarkdown(text) }}
      />
      {preview.value ? (
        <div
          class="link-preview"
          role="tooltip"
          style={{ left: `${preview.value.x}px`, top: `${preview.value.y}px` }}
        >
          <strong>{preview.value.title}</strong>
          <p class="muted">{preview.value.body}</p>
        </div>
      ) : null}
      {bubble.value ? (
        <div
          class="link-preview margin-bubble"
          role="dialog"
          aria-label="Margin note"
          style={{ left: `${bubble.value.x}px`, top: `${bubble.value.y}px` }}
        >
          <button
            class="margin-close"
            type="button"
            aria-label="Close margin note"
            onClick={() => {
              bubble.value = null;
            }}
          >
            ×
          </button>
          <blockquote>{bubble.value.quote}</blockquote>
          {bubble.value.comment ? <p>{bubble.value.comment}</p> : null}
        </div>
      ) : null}
    </>
  );
}
