// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { Link } from "react-router-dom";
import type { DirEntry } from "../../lib/directory";
import { useLang, useT } from "../layout";

/** Folders and organizers with their number of upcoming events. */
export function DirectoryList({ entries }: { entries: DirEntry[] }) {
  const t = useT();
  const lang = useLang();
  return (
    <ul className="mt-4 space-y-3">
      {entries.map((e) => (
        <li
          key={`${e.kind}:${e.slug}`}
          className="flex items-baseline justify-between gap-3 rounded-md border border-slate-300 p-3 focus-within:ring-2 focus-within:ring-brand-600 dark:border-slate-700"
        >
          <Link to={`${e.href}?lang=${lang}`} className="text-lg font-semibold text-brand-700 underline underline-offset-2 focus:outline-none dark:text-brand-300">
            {e.name}
          </Link>
          <span className="whitespace-nowrap text-sm text-slate-700 dark:text-slate-300">
            {e.count === 1 ? t("{{count}} event", { count: e.count }) : t("{{count}} events", { count: e.count })}
          </span>
        </li>
      ))}
    </ul>
  );
}
