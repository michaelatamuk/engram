import { csrfToken } from "./http";

export const backupApi = {
  encryptedBackup: async (password: string, withIndex = false) => {
    const response = await fetch("/api/backup/encrypted", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/octet-stream",
        "X-CSRF-Token": await csrfToken(),
      },
      body: JSON.stringify({ password, with_index: withIndex }),
    });
    if (!response.ok) {
      let message = `${response.status} ${response.statusText}`;
      try {
        const data = (await response.json()) as { error?: string };
        if (data?.error) message = data.error;
      } catch {
        // keep the status line
      }
      throw new Error(message);
    }
    const disposition = response.headers.get("content-disposition") ?? "";
    const match = /filename="([^"]+)"/.exec(disposition);
    return {
      blob: await response.blob(),
      filename: match?.[1] ?? "engram-backup.enc",
    };
  },
};
