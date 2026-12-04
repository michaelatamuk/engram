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

export function Markdown({ text }: { text: string }) {
  const host = useRef<HTMLDivElement>(null);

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
    <div
      ref={host}
      class="markdown"
      // Sanitised immediately above; never pass raw input to this prop.
      dangerouslySetInnerHTML={{ __html: renderMarkdown(text) }}
    />
  );
}
