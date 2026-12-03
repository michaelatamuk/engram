import { getJson, postJson } from "./http";

export type Proposal = {
  id: number;
  kind: string;
  payload: Record<string, unknown>;
  evidence: string[];
  created: string;
};

export type Contradiction = {
  entity: string;
  a: { path: string; snippet: string };
  b: { path: string; snippet: string };
};

export const curationApi = {
  proposals: () => getJson<{ items: Proposal[] }>("/api/proposals"),
  generate: () =>
    postJson<{ merges: number; links: number }>(
      "/api/proposals/generate",
      {},
    ),
  accept: (id: number) =>
    postJson<{ kind: string; result: Record<string, unknown> }>(
      "/api/proposals/accept",
      { id },
    ),
  reject: (id: number) =>
    postJson<{ rejected: number }>("/api/proposals/reject", { id }),
  contradictions: () =>
    getJson<{ items: Contradiction[] }>("/api/contradictions?limit=5"),
};
