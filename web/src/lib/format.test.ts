import { describe, expect, it } from "vitest";

import { formatStats } from "./format";

describe("formatStats", () => {
  it("uses the singular for one", () => {
    expect(formatStats(1, 1)).toBe("1 file · 1 passage");
  });

  it("uses the plural otherwise", () => {
    expect(formatStats(2, 7)).toBe("2 files · 7 passages");
    expect(formatStats(0, 0)).toBe("0 files · 0 passages");
  });
});
