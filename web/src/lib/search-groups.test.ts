import { describe, expect, it } from "vitest";

import type { Hit } from "../api/types";
import { cleanSnippet, groupHits, whyMatched } from "./search-groups";

function hit(path: string, id: number, extra: Partial<Hit> = {}): Hit {
  return {
    id,
    path,
    heading: `heading ${id}`,
    text: "text",
    snippet: "snippet",
    cosine: 0.5,
    ...extra,
  };
}

describe("groupHits", () => {
  it("collapses passages from one note into one row", () => {
    const groups = groupHits([
      hit("notes/a.md", 1),
      hit("notes/a.md", 2),
      hit("notes/a.md", 3),
    ]);

    expect(groups).toHaveLength(1);
    expect(groups[0]?.path).toBe("notes/a.md");
    expect(groups[0]?.lead.id).toBe(1);
    expect(groups[0]?.hits).toHaveLength(3);
  });

  it("preserves first-seen note order", () => {
    const groups = groupHits([
      hit("notes/a.md", 1),
      hit("notes/b.md", 2),
      hit("notes/a.md", 3),
    ]);

    expect(groups.map((group) => group.path)).toEqual([
      "notes/a.md",
      "notes/b.md",
    ]);
    expect(groups[0]?.hits.map((item) => item.id)).toEqual([1, 3]);
  });

  it("returns no groups for no hits", () => {
    expect(groupHits([])).toEqual([]);
  });
});

describe("cleanSnippet", () => {
  it("removes wiki, embed, anchor and markdown noise", () => {
    expect(
      cleanSnippet(
        "See [[reading/slow|Slow productivity]], ![[notes/missing]] ^quote **bold**",
      ),
    ).toBe("See Slow productivity, notes/missing bold");
    expect(cleanSnippet("- projects/engram")).toBe("projects/engram");
  });
});

describe("whyMatched", () => {
  it("shows both ranks when available", () => {
    expect(whyMatched(hit("a.md", 1, { vector_rank: 2, fts_rank: 5 }))).toBe(
      "matched via vector #2 · bm25 #5",
    );
  });

  it("falls back to the match kind", () => {
    expect(whyMatched(hit("a.md", 1, { cosine: 0.4 }))).toBe("semantic match");
    expect(whyMatched(hit("a.md", 1, { cosine: 0 }))).toBe("keyword match");
  });
});
