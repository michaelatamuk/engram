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
  vault_name: string;
  obsidian: boolean;
  graph: boolean;
  welcome_only: boolean;
};

export type TagCount = { tag: string; count: number };
export type TimelineMonth = {
  month: string;
  items: { path: string; date: string }[];
};

export type GraphNode = string;
export type GraphEdge = { source: string; target: string };
export type GraphResponse = {
  disabled: boolean;
  nodes: GraphNode[];
  edges: GraphEdge[];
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
  saved: { name: string; count: number; top: string | null; stale?: boolean }[];
  reviews: {
    id: number;
    annotation_id: number;
    path: string;
    quote: string;
    comment: string;
    due: string;
    interval: number;
    streak: number;
    orphaned: boolean;
  }[];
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
  tags: string[];
  title?: string;
  url?: string;
  author?: string;
  status?: string;
};

export type Link = { src: string; alias: string | null };
export type Outgoing = { dst: string; anchor: string | null; alias: string | null };
export type LinksResponse = { backlinks: Link[]; outgoing: Outgoing[] };

export type RelatedResponse = {
  items: RelatedHit[];
};

export type Annotation = {
  id: number;
  path: string;
  quote: string;
  comment: string;
  start_off: number | null;
  end_off: number | null;
  created: string;
  color: string;
  orphaned: boolean;
  page: number | null;
  rects: { x: number; y: number; width: number; height: number }[];
  tags?: string[];
};

export type NeighbourhoodNode = { path: string; depth: number };
export type Neighbourhood = {
  disabled: boolean;
  center: string;
  nodes: NeighbourhoodNode[];
  edges: GraphEdge[];
};

export type PropertyType =
  | "text"
  | "number"
  | "date"
  | "select"
  | "multi-select"
  | "checkbox"
  | "url"
  | "person";

export type PropertyDef = {
  name: string;
  type: PropertyType;
  scope: string;
  options: string[];
};

export type PropertyValue = string | string[] | boolean | number | null;

export type NoteRow = {
  path: string;
  created: string;
  modified: string;
  values: Record<string, string | string[]>;
};

export type NotesListResponse = {
  notes: NoteRow[];
  schema: PropertyDef[];
};

export type NoteProperties = {
  schema: PropertyDef[];
  values: Record<string, string | string[]>;
};

export type SettingKind =
  | "bool"
  | "int"
  | "float"
  | "nullable_float"
  | "choice"
  | "path"
  | "secret"
  | "text";

export type SettingItem = {
  key: string;
  label: string;
  help: string;
  group: string;
  level: "simple" | "advanced";
  kind: SettingKind;
  value: string | number | boolean | null;
  default: string | number | boolean | null;
  choices: string[];
  minimum: number | null;
  maximum: number | null;
  unit: string;
  restart: boolean;
  secret: boolean;
  is_set: boolean;
  source: "default" | "file" | "environment";
  locked: boolean;
  impact: string;
};

export type SettingsResponse = {
  settings: SettingItem[];
  groups: string[];
  file: string;
  version: number;
};

export type Health = {
  files: number;
  passages: number;
  last_changed: string;
  answer_model: string;
  answer_local: boolean;
  last_event: { ts: string; kind: string; ref: string } | null;
  settings_file: string;
  sentence: string;
};

export type ReadingItem = {
  path: string;
  title: string;
  url: string;
  author: string;
  saved: string;
  status: "unread" | "reading" | "done";
  highlights: number;
  words: number;
};

export type ReviewCard = {
  id: number;
  annotation_id: number;
  path: string;
  quote: string;
  comment: string;
  due: string;
  interval: number;
  streak: number;
  orphaned: boolean;
};

export type PdfPage = { page: number; text: string };
export type PdfResponse = { path: string; pages: PdfPage[] };
