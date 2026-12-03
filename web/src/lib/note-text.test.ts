import { describe, expect, it } from "vitest";

import { bodyOf, headings, readingMinutes } from "./note-text";

describe("headings", () => {
  it("keeps levels one to three and strips the markers", () => {
    expect(headings("# Title\n## Sub\n### Deep")).toEqual([
      "Title",
      "Sub",
      "Deep",
    ]);
  });

  it("ignores plain text, level four and hashes without a space", () => {
    expect(headings("text\n#### Too deep\n#nospace")).toEqual([]);
  });
});

describe("readingMinutes", () => {
  it("never drops below one minute", () => {
    expect(readingMinutes("")).toBe(1);
    expect(readingMinutes("a few words")).toBe(1);
  });

  it("uses two hundred words per minute", () => {
    const words = Array.from({ length: 401 }, () => "word").join(" ");
    expect(readingMinutes(words)).toBe(2);
  });
});

describe("bodyOf", () => {
  it("removes yaml front matter with either newline style", () => {
    expect(bodyOf("---\ntags: []\n---\nbody")).toBe("body");
    expect(bodyOf("---\r\ntags: []\r\n---\r\nbody")).toBe("body");
  });

  it("returns text without front matter unchanged", () => {
    expect(bodyOf("plain body")).toBe("plain body");
  });
});
