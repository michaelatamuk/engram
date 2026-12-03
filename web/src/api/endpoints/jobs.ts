import type { Job } from "../types";
import { getJson, postJson } from "./http";

export const jobsApi = {
  reindex: () => postJson<Job>("/api/jobs/reindex", {}),
  job: (id: string) => getJson<Job>(`/api/jobs/${id}`),
};
