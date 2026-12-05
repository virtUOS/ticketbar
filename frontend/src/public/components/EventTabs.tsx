// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Link, useSearchParams } from "react-router-dom";
import { useLang, useT } from "../layout";
import { eventTabs } from "../lib/tabs";

/** Overview, program and info pages of an event. Renders nothing without pages and program.
 *  `active` is the page slug, "" for the overview, "program" for the program. In the embed the links stay on `/embed`. */
export function EventTabs({
  slug,
  pages,
  active,
  embed,
  program,
}: {
  slug: string;
  pages: { slug: string; title: string }[];
  active: string;
  embed: boolean;
  /** Show the program tab (published program with items). */
  program: boolean;
}) {
  const t = useT();
  const lang = useLang();
  const [params] = useSearchParams();
  const tabs = eventTabs(pages, slug, embed ? params : undefined, lang, program);
  if (tabs.length === 0) return null;
  return (
    <nav aria-label={t("Event pages")} className="mb-4 border-b border-slate-200">
      <ul className="-mb-px flex flex-wrap gap-x-5">
        {tabs.map((tab) => {
          const current = tab.key === active;
          return (
            <li key={tab.key}>
              <Link
                to={tab.href}
                aria-current={current ? "page" : undefined}
                className={
                  current
                    ? "inline-block border-b-2 border-brand-600 py-2 font-semibold text-brand-700 dark:border-brand-300 dark:text-brand-300"
                    : "inline-block border-b-2 border-transparent py-2 text-slate-700 hover:text-brand-700 dark:text-slate-300"
                }
              >
                {tab.label ?? (tab.key === "program" ? t("Program") : t("Overview"))}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
