import { describe, expect, it } from "vitest";

import { dateCell } from "./notes-views";

describe("dateCell", () => {
  it("shows the property date instead of the modified date", () => {
    const note = {
      path: "notes/atlas.md",
      values: { reviewed: "2026-11-28" },
      modified: "2026-12-03T21:08:00Z",
    } as never;

    expect(dateCell(note, "reviewed")).toBe("2026-11-28");
  });

  it("falls back when the property is empty", () => {
    const note = { path: "README.md", values: {} } as never;

    expect(dateCell(note, "reviewed")).toBe("No date");
  });
});
