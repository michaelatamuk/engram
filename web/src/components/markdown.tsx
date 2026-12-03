import DOMPurify from "dompurify";
import { marked } from "marked";

marked.setOptions({ gfm: true });

/** Markdown to sanitised HTML. Every render goes through DOMPurify. */
export function renderMarkdown(text: string): string {
  const html = marked.parse(text, { async: false }) as string;
  return DOMPurify.sanitize(html, { USE_PROFILES: { html: true } });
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
