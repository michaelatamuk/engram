import { postJson } from "./http";

export type CompletedTask = {
  path: string;
  task: string;
  completed: boolean;
  due: string;
  repeat: string;
};

export const tasksApi = {
  completeTask: (path: string, task: string) =>
    postJson<CompletedTask>("/api/tasks/complete", { path, task }),
};
