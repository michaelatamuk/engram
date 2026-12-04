import { postForm } from "./http";

export type ImportKind =
  | "evernote"
  | "readwise"
  | "roam"
  | "apple"
  | "epub"
  | "transcript"
  | "csv"
  | "code"
  | "bookmarks"
  | "feeds"
  | "rss"
  | "chat"
  | "image"
  | "email"
  | "mbox"
  | "history";

export const importsApi = {
  importFile: (kind: ImportKind, file: File) => {
    const form = new FormData();
    form.append("kind", kind);
    form.append("file", file, file.name);
    return postForm<{ kind: string; result: Record<string, number> }>(
      "/api/import",
      form,
    );
  },
  importFolder: (files: File[], target: string) => {
    const form = new FormData();
    form.append("target", target);
    for (const file of files) {
      const relative =
        (file as File & { webkitRelativePath?: string }).webkitRelativePath ||
        file.name;
      form.append("files", file, relative);
    }
    return postForm<{ kind: string; result: Record<string, number> }>(
      "/api/import/tree",
      form,
    );
  },
  restoreVault: (file: File, password = "") => {
    const form = new FormData();
    form.append("confirm", "true");
    if (password) form.append("password", password);
    form.append("file", file, file.name);
    return postForm<{ result: Record<string, number> }>("/api/restore", form);
  },
};
