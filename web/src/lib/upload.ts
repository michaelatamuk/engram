import { csrfToken } from "../api/client";

export type UploadResult = {
  path?: string;
  kind?: string;
  error?: string;
};

export function uploadFile(
  file: File,
  onProgress: (percent: number) => void,
): Promise<UploadResult> {
  return new Promise<UploadResult>((resolve) => {
    const form = new FormData();
    form.append("file", file, file.name);
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText) as {
          files?: UploadResult[];
        };
        resolve(data.files?.[0] ?? { error: "the server returned nothing" });
      } catch {
        resolve({ error: "the server returned bad JSON" });
      }
    };
    xhr.onerror = () => resolve({ error: "network error" });
    void csrfToken().then((token) => {
      if (token) xhr.setRequestHeader("X-CSRF-Token", token);
      xhr.send(form);
    });
  });
}
