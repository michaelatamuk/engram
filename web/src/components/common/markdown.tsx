import DOMPurify from "dompurify";
import { marked } from "marked";

marked.setOptions({ gfm: true });

/** Markdown to sanitised HTML. Every render goes through DOMPurify. */
export function renderMarkdown(text: string): string {
  const html = marked.parse(text, { async: false }) as string;
  const safe = DOMPurify.sanitize(html, { USE_PROFILES: { html: true } });
  // Attachments live in the vault, not in the static bundle.
  return safe.replace(
    /src="(attachments\/[^"]+)"/g,
    (_match, path: string) =>
      `src="/api/attachment?path=${encodeURIComponent(path)}"`,
  );
}

export function Markdown({ text }: { text: string }) {
  return (
    <div
      class="markdown"
      // Sanitised immediately above; never pass raw input to this prop.
      dangerouslySetInnerHTML={{ __html: renderMarkdown(text) }}
    />
  );
}
