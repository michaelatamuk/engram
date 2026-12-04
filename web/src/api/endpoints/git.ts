import { getJson, postJson } from "./http";

export type GitStatus = {
  enabled: boolean;
  branch: string;
  remote: string;
  changed: string[];
  ahead: number;
  behind: number;
};

export type GitCommitResult = {
  committed: boolean;
  message: string;
  status: GitStatus;
};

export type GitActionResult = {
  output: string;
  status: GitStatus;
};

export type GitSyncResult = {
  committed: boolean;
  pull: string;
  push: string;
  status: GitStatus;
};

export const gitApi = {
  gitStatus: () => getJson<GitStatus>("/api/git"),
  gitCommit: (message = "") =>
    postJson<GitCommitResult>("/api/git/commit", { message }),
  gitPull: () => postJson<GitActionResult>("/api/git/pull", {}),
  gitPush: () => postJson<GitActionResult>("/api/git/push", {}),
  gitSync: (message = "") =>
    postJson<GitSyncResult>("/api/git/sync", { message }),
};
