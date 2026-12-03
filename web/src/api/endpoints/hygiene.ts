import { getJson } from "./http";

export type HygieneDuplicate = { id: number; keep: string; drop: string };
export type HygieneMissingLink = { id: number; src: string; dst: string };
export type HygieneBrokenLink = { src: string; dst: string };
export type HygieneStaleNote = { path: string; modified: string };

export type HygieneReport = {
  files: number;
  duplicates: HygieneDuplicate[];
  missing_links: HygieneMissingLink[];
  broken_links: HygieneBrokenLink[];
  orphans: string[];
  stale: HygieneStaleNote[];
  counts: {
    duplicates: number;
    missing_links: number;
    broken_links: number;
    orphans: number;
    stale: number;
  };
};

export const hygieneApi = {
  report: (staleDays = 90) =>
    getJson<HygieneReport>(`/api/hygiene?stale_days=${staleDays}`),
};
