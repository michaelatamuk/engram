import { getJson, postJson } from "./http";

export type ShareLink = {
  id: string;
  path: string;
  created: string;
};

export type ShareToken = ShareLink & {
  token: string;
};

export const sharesApi = {
  shares: () => getJson<{ items: ShareLink[] }>("/api/shares"),
  createShare: (path: string) =>
    postJson<ShareToken>("/api/shares", { path }),
  revokeShare: (id: string) =>
    postJson<{ revoked: boolean }>("/api/shares/revoke", { id }),
};
