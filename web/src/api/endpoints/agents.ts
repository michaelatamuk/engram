import { getJson } from "./http";

export type AgentCall = {
  ts: string;
  tool: string;
  transport: string;
  ok: boolean;
  duration_ms: number;
  error: string;
};

export const agentsApi = {
  agentActivity: () =>
    getJson<{ items: AgentCall[] }>("/api/agents/activity?limit=20"),
};
