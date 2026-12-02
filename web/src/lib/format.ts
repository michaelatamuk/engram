export function formatStats(files: number, chunks: number): string {
  const fileWord = files === 1 ? "file" : "files";
  const chunkWord = chunks === 1 ? "passage" : "passages";
  return `${files} ${fileWord} · ${chunks} ${chunkWord}`;
}
