// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Tiny Markdown parser for the legal drafts. It returns a plain data
 *  structure (no HTML), so rendering through React escapes everything.
 *  Supported: headings (#–###), paragraphs, bullet and numbered lists,
 *  **bold**, [text](url) links (http, https, mailto only) and [[PLACEHOLDER]]
 *  markers that must stay visible until a human fills them in. */

export type Inline =
  | { type: "text"; text: string }
  | { type: "strong"; text: string }
  | { type: "link"; href: string; text: string }
  | { type: "placeholder"; text: string };

export type Block =
  | { type: "heading"; level: 1 | 2 | 3; children: Inline[] }
  | { type: "paragraph"; children: Inline[] }
  | { type: "list"; ordered: boolean; items: Inline[][] };

const SAFE_HREF = /^(https?:\/\/|mailto:)/i;
const INLINE = /\[\[([^\]]+)\]\]|\[([^\]]+)\]\(([^)\s]+)\)|\*\*([^*]+)\*\*/g;

export function parseInline(source: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  const push = (text: string) => {
    if (text) out.push({ type: "text", text });
  };
  for (const m of source.matchAll(INLINE)) {
    push(source.slice(last, m.index));
    last = m.index + m[0].length;
    if (m[1] !== undefined) out.push({ type: "placeholder", text: m[1] });
    else if (m[2] !== undefined) {
      // Unsafe schemes (javascript:, data: …) are shown as plain text.
      if (SAFE_HREF.test(m[3])) out.push({ type: "link", href: m[3], text: m[2] });
      else push(m[2]);
    } else out.push({ type: "strong", text: m[4] });
  }
  push(source.slice(last));
  return out;
}

export function parseMarkdown(source: string): Block[] {
  const blocks: Block[] = [];
  let paragraph: string[] = [];
  let list: { ordered: boolean; items: string[] } | null = null;

  const flushParagraph = () => {
    if (paragraph.length) blocks.push({ type: "paragraph", children: parseInline(paragraph.join(" ")) });
    paragraph = [];
  };
  const flushList = () => {
    if (list) blocks.push({ type: "list", ordered: list.ordered, items: list.items.map(parseInline) });
    list = null;
  };

  for (const raw of source.split(/\r?\n/)) {
    const line = raw.trim();
    const heading = /^(#{1,3})\s+(.+)$/.exec(line);
    const item = /^(?:([-*])|\d+\.)\s+(.+)$/.exec(line);
    if (!line) {
      flushParagraph();
      flushList();
    } else if (heading) {
      flushParagraph();
      flushList();
      blocks.push({
        type: "heading",
        level: heading[1].length as 1 | 2 | 3,
        children: parseInline(heading[2]),
      });
    } else if (item) {
      flushParagraph();
      const ordered = item[1] === undefined;
      if (list && list.ordered !== ordered) flushList();
      list ??= { ordered, items: [] };
      list.items.push(item[2]);
    } else {
      flushList();
      paragraph.push(line);
    }
  }
  flushParagraph();
  flushList();
  return blocks;
}

/** Plain text of inline nodes (for titles). */
export function inlineText(nodes: Inline[]): string {
  return nodes.map((n) => n.text).join("");
}
