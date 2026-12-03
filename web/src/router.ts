export type Route =
  | { name: "digest" }
  | { name: "search"; q: string }
  | { name: "note"; path: string }
  | { name: "settings" }
  | { name: "tags" }
  | { name: "timeline"; tag: string };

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
  return { name: "digest" };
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
    default:
      return "/";
  }
}
