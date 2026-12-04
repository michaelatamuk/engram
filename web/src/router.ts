export type Route =
  | { name: "digest" }
  | { name: "search"; q: string }
  | { name: "note"; path: string }
  | { name: "settings" }
  | { name: "tags" }
  | { name: "timeline"; tag: string }
  | { name: "graph"; path: string }
  | { name: "notes"; where: string; sort: string }
  | { name: "reading" }
  | { name: "reader"; path: string }
  | { name: "highlights" }
  | { name: "review" }
  | { name: "capture" };

export function parseRoute(input: { pathname: string; search: string }): Route {
  const params = new URLSearchParams(input.search);

  if (input.pathname === "/search") {
    return { name: "search", q: params.get("q") ?? "" };
  }
  if (input.pathname === "/note") {
    return { name: "note", path: params.get("path") ?? "" };
  }
  if (input.pathname === "/settings") {
    return { name: "settings" };
  }
  if (input.pathname === "/tags") {
    return { name: "tags" };
  }
  if (input.pathname === "/timeline") {
    return { name: "timeline", tag: params.get("tag") ?? "" };
  }
  if (input.pathname === "/graph") {
    return { name: "graph", path: params.get("path") ?? "" };
  }
  if (input.pathname === "/notes") {
    return {
      name: "notes",
      where: params.get("where") ?? "",
      sort: params.get("sort") ?? "path",
    };
  }
  if (input.pathname === "/reading") {
    return { name: "reading" };
  }
  if (input.pathname === "/reader") {
    return { name: "reader", path: params.get("path") ?? "" };
  }
  if (input.pathname === "/highlights") {
    return { name: "highlights" };
  }
  if (input.pathname === "/review") {
    return { name: "review" };
  }
  if (input.pathname === "/capture") {
    return { name: "capture" };
  }
  return { name: "digest" };
}

function noteName(path: string): string {
  return path.split("/").pop()?.replace(/\.md$/i, "") || "Note";
}

export function routeLabel(route: Route): string {
  switch (route.name) {
    case "digest":
      return "Digest";
    case "search":
      return route.q ? `Search: ${route.q}` : "Search";
    case "note":
      return noteName(route.path);
    case "settings":
      return "Settings";
    case "tags":
      return "Tags";
    case "timeline":
      return route.tag ? `Timeline: ${route.tag}` : "Timeline";
    case "graph":
      return "Graph";
    case "notes":
      return "Notes";
    case "reading":
      return "Reading";
    case "reader":
      return `${noteName(route.path)} (reader)`;
    case "highlights":
      return "Highlights";
    case "review":
      return "Review";
    case "capture":
      return "Capture";
  }
}

export function routeTitle(route: Route): string {
  const base = noteName;
  switch (route.name) {
    case "digest":
      return "Digest — engram";
    case "search":
      return route.q ? `Search: ${route.q} — engram` : "Search — engram";
    case "note":
      return `${base(route.path)} — engram`;
    case "settings":
      return "Settings — engram";
    case "tags":
      return "Tags — engram";
    case "timeline":
      return route.tag ? `${route.tag} — timeline — engram` : "Timeline — engram";
    case "graph":
      return "Graph — engram";
    case "notes":
      return "Notes — engram";
    case "reading":
      return "Reading — engram";
    case "reader":
      return `${base(route.path)} — reader — engram`;
    case "highlights":
      return "Highlights — engram";
    case "review":
      return "Review — engram";
    case "capture":
      return "Capture — engram";
  }
}

export function routeToUrl(route: Route): string {
  switch (route.name) {
    case "search":
      return route.q ? `/search?q=${encodeURIComponent(route.q)}` : "/search";
    case "note":
      return `/note?path=${encodeURIComponent(route.path)}`;
    case "settings":
      return "/settings";
    case "tags":
      return "/tags";
    case "timeline":
      return route.tag ? `/timeline?tag=${encodeURIComponent(route.tag)}` : "/timeline";
    case "graph":
      return route.path ? `/graph?path=${encodeURIComponent(route.path)}` : "/graph";
    case "notes": {
      const params = new URLSearchParams();
      if (route.where) params.set("where", route.where);
      if (route.sort && route.sort !== "path") params.set("sort", route.sort);
      const query = params.toString();
      return query ? `/notes?${query}` : "/notes";
    }
    case "reading":
      return "/reading";
    case "reader":
      return `/reader?path=${encodeURIComponent(route.path)}`;
    case "highlights":
      return "/highlights";
    case "review":
      return "/review";
    case "capture":
      return "/capture";
    default:
      return "/";
  }
}
