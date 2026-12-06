// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Link } from "react-router-dom";
import { useLang, useT } from "../layout";

export type Crumb = { label: string; href?: string };

/** Breadcrumb trail. The first item leads to the start page (another bundle:
 *  plain `<a>`), the last is the current page (no link). */
export function Breadcrumbs({ items }: { items: Crumb[] }) {
  const t = useT();
  const lang = useLang();
  return (
    <nav aria-label={t("Breadcrumb")} className="mb-3 text-sm text-slate-600 dark:text-slate-300">
      <ol className="flex flex-wrap items-center gap-x-2 gap-y-1">
        {items.map((item, i) => {
          const last = i === items.length - 1;
          const cls = "underline underline-offset-2 hover:text-brand-700 dark:hover:text-brand-300";
          return (
            <li key={`${i}-${item.label}`} className="flex items-center gap-2">
              {i > 0 && <span aria-hidden="true">/</span>}
              {last || !item.href ? (
                <span aria-current={last ? "page" : undefined} className={last ? "font-medium text-slate-900 dark:text-slate-100" : undefined}>
                  {item.label}
                </span>
              ) : i === 0 ? (
                <a href={`${item.href}?lang=${lang}`} className={cls}>
                  {item.label}
                </a>
              ) : (
                <Link to={`${item.href}?lang=${lang}`} className={cls}>
                  {item.label}
                </Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
