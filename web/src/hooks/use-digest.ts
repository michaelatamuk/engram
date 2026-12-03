import { useSignal } from "@preact/signals";
import { useEffect } from "preact/hooks";

import { api } from "../api/client";
import type { Digest, Stats } from "../api/types";

export function useDigest() {
  const data = useSignal<Digest | null>(null);
  const error = useSignal("");
  const stats = useSignal<Stats | null>(null);

  useEffect(() => {
    api
      .digest()
      .then((digest) => {
        data.value = digest;
      })
      .catch((cause: unknown) => {
        error.value = cause instanceof Error ? cause.message : String(cause);
      });

    api
      .stats()
      .then((value) => {
        stats.value = value;
      })
      .catch(() => undefined);
  }, []);

  return { data, error, stats };
}
