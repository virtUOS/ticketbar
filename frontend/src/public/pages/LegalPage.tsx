// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState, type ReactNode } from "react";
import { PageLayout, useLang, useT } from "../layout";
import type { Lang } from "../i18n";
import { parseMarkdown, type Block, type Inline } from "../lib/markdown";

export type LegalDoc = "datenschutz" | "barrierefreiheit";

// Lazy: the Markdown drafts are only fetched for the page that is opened.
const CONTENT = import.meta.glob<string>("../../legal/content/*.md", {
  query: "?raw",
  import: "default",
});

function load(doc: LegalDoc, lang: Lang): Promise<string> {
  const loader = CONTENT[`../../legal/content/${doc}.${lang}.md`];
  return loader ? loader() : Promise.reject(new Error("missing"));
}

const TITLES: Record<LegalDoc, string> = {
  datenschutz: "Privacy policy",
  barrierefreiheit: "Accessibility statement",
};

function renderInline(nodes: Inline[]): ReactNode[] {
  return nodes.map((node, i) => {
    switch (node.type) {
      case "strong":
        return <strong key={i}>{node.text}</strong>;
      case "link":
        return (
          <a key={i} href={node.href} className="text-brand-700 underline underline-offset-2 dark:text-brand-300">
            {node.text}
          </a>
        );
      case "placeholder":
        return (
          <mark key={i} className="rounded bg-amber-200 px-1 text-slate-900">
            [[{node.text}]]
          </mark>
        );
      default:
        return node.text;
    }
  });
}

function renderBlock(block: Block, i: number): ReactNode {
  switch (block.type) {
    case "heading": {
      if (block.level === 1) return <h1 key={i} className="mt-4 text-2xl font-semibold">{renderInline(block.children)}</h1>;
      if (block.level === 2) return <h2 key={i} className="mt-6 text-lg font-semibold">{renderInline(block.children)}</h2>;
      return <h3 key={i} className="mt-4 font-semibold">{renderInline(block.children)}</h3>;
    }
    case "list": {
      const Tag = block.ordered ? "ol" : "ul";
      return (
        <Tag key={i} className={`mt-2 space-y-1 pl-6 ${block.ordered ? "list-decimal" : "list-disc"}`}>
          {block.items.map((item, j) => (
            <li key={j}>{renderInline(item)}</li>
          ))}
        </Tag>
      );
    }
    default:
      return <p key={i} className="mt-2">{renderInline(block.children)}</p>;
  }
}

/** Privacy policy / accessibility statement, rendered from the Markdown drafts. */
export function LegalPage({ doc }: { doc: LegalDoc }) {
  const t = useT();
  const lang = useLang();
  const [state, setState] = useState<{ key: string; blocks: Block[] | null } | null>(null);
  const key = `${doc}.${lang}`;

  useEffect(() => {
    document.title = `${t(TITLES[doc])} – ticketBAR`;
  }, [t, doc]);

  useEffect(() => {
    let cancelled = false;
    load(doc, lang)
      .then((md) => !cancelled && setState({ key, blocks: parseMarkdown(md) }))
      .catch(() => !cancelled && setState({ key, blocks: null }));
    return () => {
      cancelled = true;
    };
  }, [doc, lang, key]);

  const current = state?.key === key ? state : null;
  return (
    <PageLayout>
      {current === null ? (
        <p role="status">{t("Loading …")}</p>
      ) : current.blocks === null ? (
        <p role="alert">{t("Something went wrong. Please try again later.")}</p>
      ) : (
        <article className="text-slate-800 dark:text-slate-200">{current.blocks.map(renderBlock)}</article>
      )}
    </PageLayout>
  );
}
