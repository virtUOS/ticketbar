// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "./locales/de.json";
import { GENERIC, TEXTS, THROTTLED_TEXTS } from "./lib/errors";

const sources = import.meta.glob<string>(["./layout.tsx", "./router.tsx", "./pages/*.tsx", "./components/*.tsx"], {
  query: "?raw",
  import: "default",
  eager: true,
});

/** UI keys found in the sources: t("…") calls and Placeholder title="…". */
function collectKeys(): string[] {
  const keys = new Set<string>();
  const re = /\bt\(\s*"((?:[^"\\]|\\.)+)"|\btitle="([^"]+)"/g;
  for (const code of Object.values(sources)) {
    for (const m of code.matchAll(re)) keys.add(m[1] ?? m[2]);
  }
  return [...keys];
}

const formSource = import.meta.glob<string>("./lib/form.ts", { query: "?raw", import: "default", eager: true });

describe("public German dictionary", () => {
  const dictionary = de as Record<string, string>;

  it("has an entry for every error text", () => {
    const keys = [...Object.values(TEXTS), GENERIC, ...THROTTLED_TEXTS];
    expect(keys.filter((k) => !dictionary[k])).toEqual([]);
  });

  it("has an entry for every text returned by lib/form.ts", () => {
    // Texts there are plain English sentences/phrases (capitalised, with a space).
    const code = Object.values(formSource)[0];
    const keys = [...code.matchAll(/"([A-Z][^"\n]* [^"\n]*[.–…]?)"/g)].map((m) => m[1]);
    expect(keys.length).toBeGreaterThan(10);
    expect(keys.filter((k) => !dictionary[k])).toEqual([]);
  });

  it("has an entry for every string used in layout, router and pages", () => {
    const keys = collectKeys();
    expect(keys.length).toBeGreaterThan(10);
    expect(keys.filter((k) => !dictionary[k])).toEqual([]);
  });
});
