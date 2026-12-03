import { signal } from "@preact/signals";

import type { Hit } from "./api/types";
import { parseRoute, routeToUrl, type Route } from "./router";

export const route = signal<Route>(parseRoute(window.location));

const stored = localStorage.getItem("engram-theme");
export const theme = signal<"light" | "dark">(
  stored === "dark" || stored === "light"
    ? stored
    : window.matchMedia("(prefers-color-scheme: dark)").matches
      ? "dark"
      : "light",
);

export function applyTheme(): void {
  document.documentElement.dataset.theme = theme.value;
  localStorage.setItem("engram-theme", theme.value);
}

export function toggleTheme(): void {
  theme.value = theme.value === "dark" ? "light" : "dark";
  applyTheme();
}

export function navigate(next: Route): void {
  history.pushState({}, "", routeToUrl(next));
  route.value = next;
  window.scrollTo(0, 0);
}

export function startRouter(): () => void {
  const onPop = () => {
    route.value = parseRoute(window.location);
  };
  window.addEventListener("popstate", onPop);
  return () => window.removeEventListener("popstate", onPop);
}

export type Toast = { id: number; text: string };
export const toasts = signal<Toast[]>([]);
let counter = 1;
export function pushToast(text: string): void {
  const id = counter++;
  toasts.value = [...toasts.value, { id, text }];
  window.setTimeout(() => {
    toasts.value = toasts.value.filter((item) => item.id !== id);
  }, 4000);
}

export const paletteOpen = signal(false);
export const helpOpen = signal(false);
export const captureOpen = signal(false);
export const dataVersion = signal(0);

export function bumpData(): void {
  dataVersion.value += 1;
}
export const selected = signal(0);
export const searchResults = signal<Hit[]>([]);
export const source = signal<{
  path: string;
  start: number | null;
  end: number | null;
} | null>(null);

const HISTORY_KEY = "engram-queries";
export const recentQueries = signal<string[]>(
  JSON.parse(localStorage.getItem(HISTORY_KEY) ?? "[]") as string[],
);

export function rememberQuery(query: string): void {
  const value = query.trim();
  if (value.length < 2) return;
  recentQueries.value = [value, ...recentQueries.value.filter((item) => item !== value)].slice(0, 8);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(recentQueries.value));
}
