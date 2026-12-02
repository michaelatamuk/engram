import { useEffect, useState } from "preact/hooks";

import { formatStats } from "./lib/format";

type Stats = {
  files: number;
  chunks: number;
  embedder: string;
  vault: string;
};

export function App() {
  const [stats, setStats] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/stats")
      .then((response) =>
        response.ok ? response.json() : Promise.reject(new Error(`HTTP ${response.status}`)),
      )
      .then((data: Stats) => setStats(data))
      .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : String(cause)));
  }, []);

  return (
    <main class="shell">
      <header class="shell__head">
        <span class="wordmark">engram</span>
        <span class="status">{stats ? formatStats(stats.files, stats.chunks) : error ?? "loading…"}</span>
      </header>
      <p class="hint">
        The client shell is wired to the API. Search, reader and editor arrive in S8 and S9.
      </p>
      {stats ? <p class="meta">{stats.vault}</p> : null}
    </main>
  );
}
