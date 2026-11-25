// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { parseMarkdown } from "../lib/markdown";

const files = import.meta.glob<string>("../../legal/content/*.md", {
  query: "?raw",
  import: "default",
  eager: true,
});

describe("legal drafts", () => {
  const names = ["datenschutz", "barrierefreiheit"].flatMap((d) => ["de", "en"].map((l) => `${d}.${l}`));

  it.each(names)("%s exists, is marked as draft and contains placeholders", (name) => {
    const md = files[`../../legal/content/${name}.md`];
    expect(md).toBeTruthy();
    expect(md.split("\n")[0]).toMatch(/^\*\*(Entwurf|Draft) – /);
    const blocks = parseMarkdown(md);
    expect(blocks.some((b) => b.type === "heading" && b.level === 1)).toBe(true);
    expect(md).toMatch(/\[\[[^\]]+\]\]/);
  });

  it("the German privacy draft states the agreed facts", () => {
    const md = files["../../legal/content/datenschutz.de.md"];
    expect(md).toContain("180 Tage");
    expect(md).toContain("[[LÖSCHFRIST]]");
    expect(md).toContain("[[DSB-KONTAKT]]");
    expect(md).toContain("[[VERANTWORTLICHE STELLE]]");
  });
});
