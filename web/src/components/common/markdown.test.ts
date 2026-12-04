import { describe, expect, it } from "vitest";

import { renderMarkdown } from "./markdown";

describe("renderMarkdown", () => {
  it("renders headings and emphasis", () => {
    const html = renderMarkdown("# Title\n\n**bold**");
    expect(html).toContain("<h1");
    expect(html).toContain("<strong>bold</strong>");
  });

  it("removes script tags", () => {
    const html = renderMarkdown("<script>alert(1)</script>");
    expect(html.toLowerCase()).not.toContain("<script");
  });

  it("removes event handlers", () => {
    const html = renderMarkdown('<img src="x" onerror="alert(1)">');
    expect(html.toLowerCase()).not.toContain("onerror");
  });

  it("blocks javascript: links", () => {
    const html = renderMarkdown("[click](javascript:alert(1))");
    expect(html.toLowerCase()).not.toContain("javascript:");
  });

  it("blocks iframe srcdoc payloads", () => {
    const html = renderMarkdown('<iframe srcdoc="<script>alert(1)</script>"></iframe>');
    expect(html.toLowerCase()).not.toContain("srcdoc");
  });

  it("points attachment images at the vault endpoint", () => {
    const html = renderMarkdown("![shot](attachments/ab12-shot.png)");
    expect(html).toContain(
      'src="/api/attachment?path=attachments%2Fab12-shot.png"',
    );
  });

  it("points attachment links at the vault endpoint", () => {
    const html = renderMarkdown("[report](attachments/ab12-report.pdf)");
    expect(html).toContain(
      'href="/api/attachment?path=attachments%2Fab12-report.pdf"',
    );
  });

  it("renders wikilinks with a note path and alias", () => {
    const html = renderMarkdown("See [[notes/beta|Beta]].");
    expect(html).toContain('class="wikilink"');
    expect(html).toContain('data-path="notes/beta.md"');
    expect(html).toContain(">Beta</a>");
  });

  it("renders block links and anchors", () => {
    const html = renderMarkdown("A block ^b1\n\nSee [[notes/beta#^b1]].");
    expect(html).toContain('id="^b1"');
    expect(html).toContain('data-anchor="^b1"');
  });

  it("does not duplicate block ids", () => {
    const html = renderMarkdown(
      "A block ^same\n\nAnother ^same\n\nA third ^same-1",
    );
    expect(html).toContain('id="^same"');
    expect(html).toContain('id="^same-1"');
    expect(html).toContain('id="^same-1-1"');
    expect((html.match(/id="\^same"/g) ?? []).length).toBe(1);
  });

  it("adds heading ids for heading links", () => {
    const html = renderMarkdown(
      "# Why it matters\n\nSee [[notes/beta#Why it matters]].",
    );
    expect(html).toContain('<h1 id="why-it-matters">');
    expect(html).toContain('data-anchor="why-it-matters"');
  });

  it("leaves wikilinks in code fences alone", () => {
    const html = renderMarkdown("```\n[[notes/beta]]\n```");
    expect(html).not.toContain('class="wikilink"');
  });

  it("leaves wikilinks in inline code alone", () => {
    const html = renderMarkdown("Use `[[notes/beta]]` literally.");
    expect(html).not.toContain('class="wikilink"');
  });

  it("escapes an alias and marks embeds", () => {
    const html = renderMarkdown(
      "See [[notes/beta|<img src=x onerror=alert(1)>]] and ![[notes/beta]].",
    );
    expect(html).not.toContain("<img");
    expect(html).toContain("&lt;img");
    expect(html).toContain('class="wikilink-embed"');
    expect(html).toContain('data-embed-path="notes/beta.md"');
  });

  it("keeps a fallback link inside an embed", () => {
    const html = renderMarkdown("![[notes/beta|Beta]]");
    expect(html).toContain('class="wikilink"');
    expect(html).toContain('data-path="notes/beta.md"');
    expect(html).toContain(">Beta</a>");
  });
});
