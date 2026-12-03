import { useSignal, type Signal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { uploadFile } from "../lib/upload";
import { bumpData, navigate, pushToast } from "../store";

export type Upload = {
  id: string;
  name: string;
  percent: number;
  state: "uploading" | "done" | "error";
  path?: string;
  kind?: string;
  error?: string;
};

export type DropZoneController = {
  dragging: boolean;
  uploads: Signal<Upload[]>;
  clear: () => void;
};

export function useDropZone(): DropZoneController {
  const depth = useSignal(0);
  const uploads = useSignal<Upload[]>([]);
  const dragging = depth.value > 0;

  async function run(files: File[]) {
    if (!files.length) return;
    const batch = files.slice(0, 20);
    const created: string[] = [];

    for (const file of batch) {
      const id = `${Date.now()}-${Math.random()}`;
      const entry: Upload = {
        id,
        name: file.name,
        percent: 0,
        state: "uploading",
      };
      uploads.value = [...uploads.value, entry].slice(-6);

      const result = await uploadFile(file, (percent) => {
        uploads.value = uploads.value.map((item) =>
          item.id === id ? { ...item, percent } : item,
        );
      });

      uploads.value = uploads.value.map((item) =>
        item.id === id
          ? {
              ...item,
              percent: 100,
              state: result.error ? "error" : "done",
              path: result.path,
              kind: result.kind,
              error: result.error,
            }
          : item,
      );

      if (!result.error && result.kind === "note" && result.path) {
        created.push(result.path);
      }
    }

    bumpData();
    if (created.length === 1) {
      pushToast("Captured one note");
      navigate({ name: "note", path: created[0] ?? "" });
    } else if (created.length > 1) {
      pushToast(`${created.length} notes captured`);
    }
  }

  useEffect(() => {
    const hasFiles = (event: DragEvent) =>
      Array.from(event.dataTransfer?.types ?? []).includes("Files");

    const enter = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      depth.value += 1;
    };
    const over = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
    };
    const leave = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      depth.value = Math.max(depth.value - 1, 0);
    };
    const drop = (event: DragEvent) => {
      if (!hasFiles(event)) return;
      event.preventDefault();
      depth.value = 0;
      const files = Array.from(event.dataTransfer?.files ?? []);
      void run(files);
    };

    window.addEventListener("dragenter", enter);
    window.addEventListener("dragover", over);
    window.addEventListener("dragleave", leave);
    window.addEventListener("drop", drop);
    return () => {
      window.removeEventListener("dragenter", enter);
      window.removeEventListener("dragover", over);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("drop", drop);
    };
  }, []);

  return {
    dragging,
    uploads,
    clear: () => {
      uploads.value = [];
    },
  };
}
