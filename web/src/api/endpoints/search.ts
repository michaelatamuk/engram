import type {
  Digest,
  GraphResponse,
  LinksResponse,
  Neighbourhood,
  RelatedResponse,
  SearchResponse,
  Stats,
  TagCount,
  TimelineMonth,
} from "../types";
import { getJson, postJson } from "./http";

export type SavedSearch = {
  name: string;
  query: string;
  frequency: string;
  last_run?: string | null;
  last_research?: string | null;
};

export type ResearchWritten = {
  name: string;
  path: string;
  items: number;
};

export const searchApi = {
  stats: () => getJson<Stats>("/api/stats"),
  search: (query: string, signal?: AbortSignal) =>
    getJson<SearchResponse>(
      `/api/search?q=${encodeURIComponent(query)}&explain=1`,
      signal,
    ),
  saved: () => getJson<{ items: SavedSearch[] }>("/api/saved"),
  saveSearch: (name: string, query: string, frequency: string) =>
    postJson<SavedSearch>("/api/saved", { name, query, frequency }),
  removeSearch: (name: string) =>
    postJson<{ removed: number }>("/api/saved/remove", { name }),
  research: (name?: string, force = false) =>
    postJson<{ written: ResearchWritten[] }>("/api/research", { name, force }),
  digest: () => getJson<Digest>("/api/digest"),
  related: (path: string) =>
    getJson<RelatedResponse>(`/api/related?path=${encodeURIComponent(path)}`),
  links: (path: string) =>
    getJson<LinksResponse>(`/api/links?path=${encodeURIComponent(path)}`),
  tags: () => getJson<{ items: TagCount[] }>("/api/tags"),
  timeline: (tag?: string) =>
    getJson<{ months: TimelineMonth[] }>(
      tag ? `/api/timeline?tag=${encodeURIComponent(tag)}` : "/api/timeline",
    ),
  graph: () => getJson<GraphResponse>("/api/graph"),
  neighbourhood: (path: string) =>
    getJson<Neighbourhood>(
      `/api/neighbourhood?path=${encodeURIComponent(path)}`,
    ),
};
