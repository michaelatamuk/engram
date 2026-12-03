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
});
