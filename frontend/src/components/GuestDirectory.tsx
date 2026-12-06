// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { DirEntry } from "../lib/directory";
import { API_BASE } from "../api/client";
import { loadDirectory } from "../lib/guestDirectory";

/** Overview of organizers with current events for guests; renders nothing when empty or on error.
 *  Plain links: the public pages are a separate bundle (full page load). */
export function GuestDirectory() {
  const { t } = useTranslation();
  const [entries, setEntries] = useState<DirEntry[]>([]);
  useEffect(() => {
    let cancelled = false;
    void loadDirectory((url, init) => fetch(url, init), API_BASE).then((e) => {
      if (!cancelled) setEntries(e);
    });
    return () => {
      cancelled = true;
    };
  }, []);
  if (entries.length === 0) return null;
  return (
    <section className="mx-auto mt-10 max-w-2xl">
      <h2 className="text-lg font-semibold">{t("Current events")}</h2>
      <ul className="mt-3 divide-y divide-slate-200 rounded-2xl border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
        {entries.map((e) => (
          <li key={`${e.kind}:${e.slug}`}>
            <a href={e.href} className="flex items-center justify-between gap-3 px-4 py-3 hover:bg-slate-50 dark:hover:bg-slate-900">
              <span className="font-medium">{e.name}</span>
              <span className="text-sm text-slate-500 dark:text-slate-400">{t("{{count}} events", { count: e.count })}</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
