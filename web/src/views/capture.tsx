import { useEffect } from "preact/hooks";

import { captureDraft, captureOpen } from "../store";

export function CaptureLanding() {
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    captureDraft.value = {
      text: params.get("text") ?? "",
      url: params.get("url") ?? "",
    };
    captureOpen.value = true;
  }, []);

  return (
    <>
      <div class="skeleton" />
      <div class="skeleton" />
    </>
  );
}
