import { getJson, postJson } from "./http";

export type AgentCall = {
  ts: string;
  tool: string;
  transport: string;
  agent: string;
  ok: boolean;
  duration_ms: number;
  error: string;
};

export type AgentStat = {
  name: string;
  calls: number;
  errors: number;
  p50_ms: number;
};

export type AgentSummary = {
  total: number;
  errors: number;
  today: number;
  p50_ms: number;
  p95_ms: number;
  by_tool: AgentStat[];
  by_agent: AgentStat[];
};

export type AgentToken = {
  name: string;
  scopes: string[];
  fact_scopes: string[];
  created: string;
  last_used: string;
  revoked: boolean;
  calls_today: number;
};

export const agentsApi = {
  agentActivity: () =>
    getJson<{ items: AgentCall[] }>("/api/agents/activity?limit=20"),
  agentSummary: () => getJson<AgentSummary>("/api/agents/summary"),
  tokens: () =>
    getJson<{ items: AgentToken[] }>("/api/agents/tokens"),
  createToken: (
    name: string,
    scopes: string,
    factScopes = "user",
  ) =>
    postJson<{
      name: string;
      scopes: string[];
      fact_scopes: string[];
      token: string;
      created: string;
    }>("/api/agents/tokens", {
      name,
      scopes,
      fact_scopes: factScopes,
    }),
  revokeToken: (name: string) =>
    postJson<{ revoked: string }>("/api/agents/tokens/revoke", {
      name,
    }),
};
