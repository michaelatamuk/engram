import { postJson } from "./http";

export type WeeklyReview = {
  path: string;
  week: string;
  start: string;
  end: string;
  notes: number;
  tasks: number;
};

export const weeklyApi = {
  writeWeekly: () => postJson<WeeklyReview>("/api/weekly", {}),
};
