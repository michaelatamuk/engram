import type { Hit } from "../api/types";

export type SearchGroup = {
  path: string;
  lead: Hit;
  hits: Hit[];
};

/** Collapse passages into one row per note, preserving first-seen order. */
export function groupHits(hits: Hit[]): SearchGroup[] {
  const groups = new Map<string, SearchGroup>();
  for (const hit of hits) {
    const existing = groups.get(hit.path);
    if (existing) {
      existing.hits.push(hit);
    } else {
      groups.set(hit.path, { path: hit.path, lead: hit, hits: [hit] });
    }
  }
  return [...groups.values()];
}

/** Strip wiki/embed/anchor syntax and markdown noise from a result snippet. */
export function cleanSnippet(text: string): string {
  return text
    .replace(
      /!?\[\[([^\]|#]+)(?:#[^\]|]+)?(?:\|([^\]]+))?\]\]/g,
      (_match, target: string, label?: string) => label || target,
    )
    .replace(/\^[\w-]+/g, "")
    .replace(/[*_`>#]+/g, " ")
    .replace(/\s+/g, " ")
    .replace(/^[-*+]\s+/, "")
    .trim();
}

/** A short, honest explanation of why the lead passage matched. */
export function whyMatched(hit: Hit): string {
  const ranks: string[] = [];
  if (hit.vector_rank) ranks.push(`vector #${hit.vector_rank}`);
  if (hit.fts_rank) ranks.push(`bm25 #${hit.fts_rank}`);
  if (ranks.length > 0) return `matched via ${ranks.join(" · ")}`;
  return hit.cosine > 0 ? "semantic match" : "keyword match";
}
