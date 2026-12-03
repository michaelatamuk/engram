import { describe, expect, it } from "vitest";

import { parseRoute, routeToUrl } from "./router";

describe("parseRoute", () => {
  it("defaults to the digest", () => {
    expect(parseRoute({ pathname: "/", search: "" })).toEqual({ name: "digest" });
  });

  it("reads the search query", () => {
    expect(parseRoute({ pathname: "/search", search: "?q=atlas%20search" })).toEqual({
      name: "search",
      q: "atlas search",
    });
  });

  it("reads the note path", () => {
    expect(parseRoute({ pathname: "/note", search: "?path=notes%2Fatlas.md" })).toEqual({
      name: "note",
      path: "notes/atlas.md",
    });
  });

  it("reads settings", () => {
    expect(parseRoute({ pathname: "/settings", search: "" })).toEqual({
      name: "settings",
    });
  });

  it("reads the capture landing", () => {
    expect(parseRoute({ pathname: "/capture", search: "" })).toEqual({
      name: "capture",
    });
  });

  it("falls back to the digest for unknown routes", () => {
    expect(parseRoute({ pathname: "/nope", search: "" })).toEqual({ name: "digest" });
  });
});

describe("routeToUrl", () => {
  it("round-trips a search", () => {
    const url = routeToUrl({ name: "search", q: "a & b" });
    expect(url).toBe("/search?q=a%20%26%20b");
    expect(parseRoute({ pathname: "/search", search: url.split("?")[1] ?? "" })).toEqual({
      name: "search",
      q: "a & b",
    });
  });

  it("writes a plain search path when the query is empty", () => {
    expect(routeToUrl({ name: "search", q: "" })).toBe("/search");
  });

  it("encodes note paths", () => {
    expect(routeToUrl({ name: "note", path: "notes/a b.md" })).toBe(
      "/note?path=notes%2Fa%20b.md",
    );
  });
});
