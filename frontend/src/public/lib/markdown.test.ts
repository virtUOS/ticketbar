// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { inlineText, parseInline, parseMarkdown } from "./markdown";

describe("parseMarkdown", () => {
  it("parses headings and paragraphs (lines of a paragraph are joined)", () => {
    expect(parseMarkdown("# Title\n\n## Sub\nfirst\nsecond\n\n### Third")).toEqual([
      { type: "heading", level: 1, children: [{ type: "text", text: "Title" }] },
      { type: "heading", level: 2, children: [{ type: "text", text: "Sub" }] },
      { type: "paragraph", children: [{ type: "text", text: "first second" }] },
      { type: "heading", level: 3, children: [{ type: "text", text: "Third" }] },
    ]);
  });

  it("parses bullet and numbered lists", () => {
    expect(parseMarkdown("- a\n- b\n\n1. x\n2. y")).toEqual([
      { type: "list", ordered: false, items: [[{ type: "text", text: "a" }], [{ type: "text", text: "b" }]] },
      { type: "list", ordered: true, items: [[{ type: "text", text: "x" }], [{ type: "text", text: "y" }]] },
    ]);
  });

  it("ends a list at the next paragraph", () => {
    const blocks = parseMarkdown("- a\nafter");
    expect(blocks.map((b) => b.type)).toEqual(["list", "paragraph"]);
  });

  it("keeps HTML as literal text (React escapes it on render)", () => {
    const [p] = parseMarkdown("<script>alert(1)</script> <b>x</b>");
    expect(p).toEqual({
      type: "paragraph",
      children: [{ type: "text", text: "<script>alert(1)</script> <b>x</b>" }],
    });
  });
});

describe("parseInline", () => {
  it("allows http, https and mailto links", () => {
    expect(parseInline("[a](https://x.de) [b](http://x.de) [c](mailto:a@b.de)")).toEqual([
      { type: "link", href: "https://x.de", text: "a" },
      { type: "text", text: " " },
      { type: "link", href: "http://x.de", text: "b" },
      { type: "text", text: " " },
      { type: "link", href: "mailto:a@b.de", text: "c" },
    ]);
  });

  it("renders other schemes as plain text", () => {
    expect(parseInline("[x](javascript:alert(1))")).toEqual([{ type: "text", text: "x" }, { type: "text", text: ")" }]);
    expect(parseInline("[x](data:text/html,hi) [y](/relative)")).toEqual([
      { type: "text", text: "x" },
      { type: "text", text: " " },
      { type: "text", text: "y" },
    ]);
  });

  it("marks placeholders so they can be highlighted", () => {
    const nodes = parseInline("Stelle: [[VERANTWORTLICHE STELLE]], **fett**");
    expect(nodes).toEqual([
      { type: "text", text: "Stelle: " },
      { type: "placeholder", text: "VERANTWORTLICHE STELLE" },
      { type: "text", text: ", " },
      { type: "strong", text: "fett" },
    ]);
    expect(inlineText(nodes)).toBe("Stelle: VERANTWORTLICHE STELLE, fett");
  });
});
