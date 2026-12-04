import { describe, expect, it } from "vitest";

import { parseRoute, routeLabel, routeTitle, routeToUrl } from "./router";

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

describe("routeTitle", () => {
  it("names notes and searches", () => {
    expect(routeTitle({ name: "note", path: "notes/atlas.md" })).toBe(
      "atlas — engram",
    );
    expect(routeTitle({ name: "search", q: "atlas" })).toBe(
      "Search: atlas — engram",
    );
  });

  it("names the main pages", () => {
    expect(routeTitle({ name: "digest" })).toBe("Digest — engram");
    expect(routeTitle({ name: "settings" })).toBe("Settings — engram");
    expect(routeTitle({ name: "review" })).toBe("Review — engram");
  });
});

describe("routeLabel", () => {
  it("shows the note or search context", () => {
    expect(routeLabel({ name: "note", path: "notes/atlas.md" })).toBe("atlas");
    expect(routeLabel({ name: "search", q: "atlas" })).toBe("Search: atlas");
    expect(routeLabel({ name: "digest" })).toBe("Digest");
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
