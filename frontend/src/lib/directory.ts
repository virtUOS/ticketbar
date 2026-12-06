// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Directory of organizer folders and organizers (`/api/public/directory/`).
 *  Pure helpers, shared by the public bundle and the admin start page: no
 *  React, nothing from `src/public`. */

export type DirFolder = { slug: string; name: string; parent: string | null; count: number };
export type DirOrganizer = { slug: string; name: string; folder: string | null; count: number };
export type Directory = { folders: DirFolder[]; organizers: DirOrganizer[] };
export type DirEntry = { kind: "folder" | "organizer"; slug: string; name: string; count: number; href: string };

const byName = (a: { name: string }, b: { name: string }) => a.name.localeCompare(b.name);

/** Direct children of `folder` (`null` = top level): folders first, then organizers, each by name. */
export function entriesIn(dir: Directory, folder: string | null): DirEntry[] {
  const folders = dir.folders
    .filter((f) => f.parent === folder)
    .sort(byName)
    .map((f): DirEntry => ({ kind: "folder", slug: f.slug, name: f.name, count: f.count, href: `/f/${encodeURIComponent(f.slug)}` }));
  const organizers = dir.organizers
    .filter((o) => o.folder === folder)
    .sort(byName)
    .map((o): DirEntry => ({ kind: "organizer", slug: o.slug, name: o.name, count: o.count, href: `/o/${encodeURIComponent(o.slug)}` }));
  return [...folders, ...organizers];
}

/** Folders from the top down to and including `folder`; `[]` if unknown. */
export function pathTo(dir: Directory, folder: string): { slug: string; name: string }[] {
  const path: { slug: string; name: string }[] = [];
  const seen = new Set<string>();
  let current: string | null = folder;
  while (current !== null) {
    const f: DirFolder | undefined = dir.folders.find((x) => x.slug === current);
    if (!f || seen.has(f.slug)) return [];
    seen.add(f.slug);
    path.unshift({ slug: f.slug, name: f.name });
    current = f.parent;
  }
  return path;
}

export type FolderView =
  | { kind: "missing" }
  | { kind: "folder"; name: string; path: { slug: string; name: string }[]; entries: DirEntry[] };

/** What the folder page shows for `slug`: not found, or name, breadcrumb path and entries. */
export function folderView(dir: Directory, slug: string): FolderView {
  const path = pathTo(dir, slug);
  if (path.length === 0) return { kind: "missing" };
  return { kind: "folder", name: path[path.length - 1].name, path, entries: entriesIn(dir, slug) };
}

/** Hint above an organizer's list: an existing organizer may have no upcoming events. */
export function organizerNotice(events: readonly unknown[]): "empty" | null {
  return events.length === 0 ? "empty" : null;
}
