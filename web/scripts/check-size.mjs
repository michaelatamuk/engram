// Fails the build when the client grows past its budget.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const assets = fileURLToPath(
  new URL("../../src/engram/interfaces/web/dist/assets/", import.meta.url),
);
const budget = { js: 150 * 1024, css: 20 * 1024 };

let failed = false;

for (const name of readdirSync(assets)) {
  const kind = name.endsWith(".js") ? "js" : name.endsWith(".css") ? "css" : null;
  if (!kind) continue;

  const size = gzipSync(readFileSync(join(assets, name))).length;
  const label = (size / 1024).toFixed(1);
  console.log(`${kind.padEnd(3)} ${label.padStart(6)} kB gzip  ${name}`);

  if (size > budget[kind]) {
    console.error(`over budget: ${kind} is ${label} kB, limit ${budget[kind] / 1024} kB`);
    failed = true;
  }
}

process.exit(failed ? 1 : 0);
