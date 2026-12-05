// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Tabs between an event's overview, its program and its info pages. Without
 *  pages and program there are no tabs at all (the caller then shows no tab bar). */
export type EventTab = { key: string; label: string | null; href: string };

/** `base` is the event slug. Standalone the links go to `/e/<slug>[/<page>]`
 *  (with `lang` if given); with `embedQuery` (the current `/embed` query) they
 *  stay on `/embed` and keep all other parameters such as `organizer` and `lang`.
 *  The overview tab has `key: ""` and `label: null` (the caller names it); with
 *  `program` the tab `key: "program"` (also `label: null`) follows it. */
export function eventTabs(
  pages: { slug: string; title: string }[],
  base: string,
  embedQuery?: URLSearchParams,
  lang?: string,
  program = false,
): EventTab[] {
  if (pages.length === 0 && !program) return [];
  const href = (page: string, view = ""): string => {
    if (embedQuery) {
      // Stable order: event, page or view, then everything else (organizer, lang, …).
      const q = new URLSearchParams({ event: base });
      if (page) q.set("page", page);
      if (view) q.set("view", view);
      embedQuery.forEach((v, k) => {
        if (k !== "event" && k !== "page" && k !== "view") q.append(k, v);
      });
      return `/embed?${q}`;
    }
    const sub = page || view;
    const path = `/e/${encodeURIComponent(base)}${sub ? `/${encodeURIComponent(sub)}` : ""}`;
    return lang ? `${path}?lang=${lang}` : path;
  };
  return [
    { key: "", label: null, href: href("") },
    ...(program ? [{ key: "program", label: null, href: href("", "program") }] : []),
    ...pages.map((p) => ({ key: p.slug, label: p.title, href: href(p.slug) })),
  ];
}
