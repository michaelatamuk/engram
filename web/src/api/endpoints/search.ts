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
import { getJson } from "./http";

export const searchApi = {
  stats: () => getJson<Stats>("/api/stats"),
  search: (query: string, signal?: AbortSignal) =>
    getJson<SearchResponse>(
      `/api/search?q=${encodeURIComponent(query)}&explain=1`,
      signal,
    ),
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
