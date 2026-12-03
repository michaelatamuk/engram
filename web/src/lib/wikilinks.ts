const WIKILINK =
  /(!?)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]/g;
const FENCE = /(```[\s\S]*?```|~~~[\s\S]*?~~~)/g;
const INLINE_CODE = /(`[^`\n]*`)/g;

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Stable heading id: lowercase, accents dropped, punctuation collapsed. */
export function slugify(value: string): string {
  return (
    value
      .toLowerCase()
      .normalize("NFKD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-+|-+$/g, "") || "section"
  );
}

function anchorId(anchor: string): string {
  const raw = anchor.trim();
  return raw.startsWith("^") ? raw : slugify(raw);
}

function notePath(target: string): string {
  const path = target.trim().replace(/\\/g, "/").replace(/^\/+/, "");
  return /\.md$/i.test(path) ? path : `${path}.md`;
}

function replaceLinks(segment: string): string {
  return segment.replace(
    WIKILINK,
    (_match, bang: string, targetRaw: string, anchorRaw, aliasRaw) => {
      const target = targetRaw.trim();
      if (!target) return _match;
      const anchor = anchorRaw ? anchorId(anchorRaw) : "";
      const label = (aliasRaw ?? target).trim() || target;
      const path = notePath(target);
      const href = `/note?path=${encodeURIComponent(path)}${
        anchor ? `#${encodeURIComponent(anchor)}` : ""
      }`;
      const link =
        `<a class="wikilink" href="${escapeHtml(href)}"` +
        ` data-path="${escapeHtml(path)}"` +
        (anchor ? ` data-anchor="${escapeHtml(anchor)}"` : "") +
        `>${escapeHtml(label)}</a>`;
      return bang
        ? `<span class="wikilink-embed" data-embed-path="${escapeHtml(path)}">${link}</span>`
        : link;
    },
  );
}

/** Transform text, leaving fenced blocks and inline code untouched. */
function mapOutsideCode(
  text: string,
  transform: (segment: string) => string,
): string {
  return text
    .split(FENCE)
    .map((part, index) => {
      if (index % 2 === 1) return part;
      return part
        .split(INLINE_CODE)
        .map((piece, pieceIndex) =>
          pieceIndex % 2 === 1 ? piece : transform(piece),
        )
        .join("");
    })
    .join("");
}

/** Turn `[[note#anchor|alias]]` and `![[note]]` into clickable links. */
export function expandWikilinks(text: string): string {
  return mapOutsideCode(text, replaceLinks);
}

/** Give a paragraph ending in `^block-id` a stable anchor. */
export function expandBlockAnchors(text: string): string {
  const used = new Set<string>();
  return text
    .split(FENCE)
    .map((part, index) => {
      if (index % 2 === 1) return part;
      return part
        .split("\n")
        .map((line) => {
          const match = line.match(/^(.*\S)\s+\^([A-Za-z0-9_-]+)\s*$/);
          if (!match) return line;
          const block = match[2];
          if (!block) return line;
          let anchor = `^${block}`;
          let count = 0;
          while (used.has(anchor)) {
            count += 1;
            anchor = `^${block}-${count}`;
          }
          used.add(anchor);
          return `${match[1]} <a class="block-anchor" id="${anchor}"></a>`;
        })
        .join("\n");
    })
    .join("");
}

/** Add ids to rendered headings so `[[note#Heading]]` can scroll to them. */
export function addHeadingIds(html: string): string {
  const seen = new Map<string, number>();
  return html.replace(
    /<h([1-6])>([\s\S]*?)<\/h\1>/g,
    (_match, level: string, inner: string) => {
      const text = inner.replace(/<[^>]*>/g, "");
      const base = slugify(text);
      const count = seen.get(base) ?? 0;
      seen.set(base, count + 1);
      const id = count === 0 ? base : `${base}-${count}`;
      return `<h${level} id="${id}">${inner}</h${level}>`;
    },
  );
}
