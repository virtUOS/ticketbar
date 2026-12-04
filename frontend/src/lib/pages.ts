// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Helpers of the "Pages" tab (info pages of an event). */
import { slugify } from "./slug";

/** Mirror of `RESERVED_PAGE_SLUGS` in `backend/program/models.py` (the server decides; this only avoids a round trip). */
const RESERVED = ["program", "register", "contributions"];
const MAX_LENGTH = 60;

/** Slug suggested for a page title: unique among `taken`, not reserved, at most 60 characters. */
export function suggestPageSlug(title: string, taken: string[]): string {
  const base = slugify(title) || "seite";
  const used = new Set([...RESERVED, ...taken]);
  if (!used.has(base)) return base;
  for (let n = 2; ; n++) {
    const suffix = `-${n}`;
    const candidate = `${base.slice(0, MAX_LENGTH - suffix.length).replace(/-+$/, "")}${suffix}`;
    if (!used.has(candidate)) return candidate;
  }
}

/** `ids` with `id` moved one place up (-1) or down (1); unchanged at the ends or for an unknown id. */
export function moveId(ids: number[], id: number, delta: -1 | 1): number[] {
  const from = ids.indexOf(id);
  const to = from + delta;
  if (from < 0 || to < 0 || to >= ids.length) return ids;
  const next = [...ids];
  [next[from], next[to]] = [next[to], next[from]];
  return next;
}
