export type Hit = {
  path: string;
  heading: string;
  text: string;
  snippet: string;
  cosine: number;
  start?: number | null;
  end?: number | null;
};

export type Source = {
  n: number;
  path: string;
  heading: string;
  start: number | null;
  end: number | null;
};

export type Stats = {
  files: number;
  chunks: number;
  vectors: number;
  embedder: string;
  vault: string;
};

export type RelatedHit = {
  path: string;
  score: number;
  reason: string;
};

export type Digest = {
  date: string;
  recent: { ts: string; kind: string; ref: string }[];
  tasks: { path: string; task: string }[];
  on_this_day: { path: string; created: string }[];
  projects: { project: string; notes: number }[];
  zero_results: { text: string; attempts: number }[];
  serendipity: string | null;
  saved: { name: string; count: number; top: string | null }[];
};

export type Job = {
  id: string;
  kind: string;
  status: "running" | "done" | "failed";
  counters?: Record<string, number> | null;
  error?: string;
};

export type SearchResponse = {
  items: Hit[];
  error?: string;
};

export type NoteResponse = {
  path: string;
  text: string;
  raw: string;
  sha: string;
  modified: string;
};

export type Link = { src: string; alias: string | null };
export type Outgoing = { dst: string; anchor: string | null; alias: string | null };
export type LinksResponse = { backlinks: Link[]; outgoing: Outgoing[] };

export type RelatedResponse = {
  items: RelatedHit[];
};
