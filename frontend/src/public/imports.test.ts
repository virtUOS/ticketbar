// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";

// The public bundle must stay small and must not pull in admin code.
// Sources are read through Vite (no node types in this project); keys are
// relative to src/public, e.g. "./lib/errors.ts".
const sources = import.meta.glob<string>("./**/*.{ts,tsx}", {
  query: "?raw",
  import: "default",
  eager: true,
});

// Paths relative to src/public (outside of it: "../…").
const FORBIDDEN_PATHS = ["../pages", "../components", "../api/manage", "../session", "../translation"];
const FORBIDDEN_PACKAGES = ["i18next", "react-i18next", "i18next-browser-languagedetector"];

function resolveFrom(file: string, spec: string): string {
  const parts = file.split("/").slice(0, -1).filter((seg) => seg !== ".");
  for (const seg of spec.split("/")) {
    if (seg === "." || seg === "") continue;
    if (seg === ".." && parts.length > 0 && parts[parts.length - 1] !== "..") parts.pop();
    else parts.push(seg);
  }
  return parts.join("/").replace(/^\.$/, "");
}

function specifiers(code: string): string[] {
  const out: string[] = [];
  const re = /(?:\bfrom\s*|\bimport\s*\(?\s*|\bimport\s+)["']([^"']+)["']/g;
  for (let m = re.exec(code); m; m = re.exec(code)) out.push(m[1]);
  return out;
}

describe("src/public import boundary", () => {
  const files = Object.keys(sources).filter((f) => !f.endsWith(".test.ts"));

  it("finds the source files", () => {
    expect(files.length).toBeGreaterThan(5);
  });

  it("resolves relative paths against the importing file", () => {
    expect(resolveFrom("./lib/x.ts", "../../pages/A")).toBe("../pages/A");
    expect(resolveFrom("./layout.tsx", "./lib/errors")).toBe("lib/errors");
  });

  it("imports nothing from admin code or i18next", () => {
    const violations: string[] = [];
    for (const file of files) {
      for (const spec of specifiers(sources[file])) {
        if (FORBIDDEN_PACKAGES.some((p) => spec === p || spec.startsWith(p + "/"))) {
          violations.push(`${file}: ${spec}`);
        }
        if (!spec.startsWith(".")) continue;
        const target = resolveFrom(file, spec);
        if (FORBIDDEN_PATHS.some((f) => target === f || target.startsWith(f + "/") || target.startsWith(f + "."))) {
          violations.push(`${file}: ${spec}`);
        }
      }
    }
    expect(violations).toEqual([]);
  });
});
