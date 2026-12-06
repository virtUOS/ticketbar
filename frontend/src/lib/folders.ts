// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { Folder } from "../api/types";

export type FolderOption = { id: number; label: string; depth: number };

/** Folders in tree order (parents before children, siblings by name) with their path as label
 *  ("A › B › C"). `exclude` drops that folder and its subtree (parent choice when moving);
 *  `maxDepth` drops folders deeper than that (root = 1, like the backend). */
export function folderOptions(folders: Folder[], opts: { exclude?: number; maxDepth?: number } = {}): FolderOption[] {
  const byParent = new Map<number | null, Folder[]>();
  for (const f of folders) {
    const siblings = byParent.get(f.parent) ?? [];
    siblings.push(f);
    byParent.set(f.parent, siblings);
  }
  const out: FolderOption[] = [];
  const walk = (parent: number | null, depth: number, path: string[]) => {
    const siblings = (byParent.get(parent) ?? []).slice().sort((a, b) => a.name.localeCompare(b.name));
    for (const f of siblings) {
      if (f.id === opts.exclude) continue;
      if (opts.maxDepth !== undefined && depth > opts.maxDepth) continue;
      const names = [...path, f.name];
      out.push({ id: f.id, label: names.join(" › "), depth });
      walk(f.id, depth + 1, names);
    }
  };
  walk(null, 1, []);
  return out;
}
