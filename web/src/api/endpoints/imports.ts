import { postForm } from "./http";

export type ImportKind = "evernote" | "readwise";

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
  restoreVault: (file: File) => {
    const form = new FormData();
    form.append("confirm", "true");
    form.append("file", file, file.name);
    return postForm<{ result: Record<string, number> }>("/api/restore", form);
  },
};
