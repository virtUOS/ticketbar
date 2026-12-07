// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Fails if the gzip size of the public entry (JS + CSS incl. all imported
 *  chunks) exceeds the budget. Reads the Vite manifest; `npm run check:bundle`
 *  builds first, so the measurement is never taken from a stale `dist/`. */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const ENTRY = "public.html";
const BUDGET = 120 * 1024; // 122,880 bytes
const MIN = 20_000; // below this the check probably measured nothing

const dist = fileURLToPath(new URL("../dist/", import.meta.url));
const manifest = JSON.parse(readFileSync(join(dist, ".vite/manifest.json"), "utf8"));

if (!manifest[ENTRY]) {
  console.error(`check-bundle: entry ${ENTRY} missing from dist/.vite/manifest.json`);
  process.exit(1);
}

const files = new Set();
const seen = new Set();
function collect(key) {
  if (seen.has(key)) return;
  seen.add(key);
  const chunk = manifest[key];
  if (!chunk) throw new Error(`manifest entry ${key} missing`);
  if (chunk.file) files.add(chunk.file);
  for (const css of chunk.css ?? []) files.add(css);
  for (const imp of chunk.imports ?? []) collect(imp);
}
collect(ENTRY);

let total = 0;
for (const file of [...files].sort()) {
  const size = gzipSync(readFileSync(join(dist, file)), { level: 9 }).length;
  total += size;
  console.log(`${String(size).padStart(8)}  ${file}`);
}
console.log(`${String(total).padStart(8)}  total gzip (budget ${BUDGET})`);

if (total > BUDGET) {
  console.error(`check-bundle: over budget by ${total - BUDGET} bytes`);
  process.exit(1);
}
if (total < MIN) {
  console.error(`check-bundle: total below ${MIN} bytes, measurement looks broken`);
  process.exit(1);
}
