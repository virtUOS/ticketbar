// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers of the guest start page overview. */
import { entriesIn, type DirEntry, type Directory } from "./directory";

type FetchLike = (
  url: string,
  init: { credentials: "omit" },
) => Promise<{ ok: boolean; json: () => Promise<unknown> }>;

const isDirectory = (d: unknown): d is Directory =>
  typeof d === "object" && d !== null && Array.isArray((d as Directory).folders) && Array.isArray((d as Directory).organizers);

/** Top-level entries of the public directory; [] on any fetch, HTTP or JSON error. */
export async function loadDirectory(fetchFn: FetchLike, base: string): Promise<DirEntry[]> {
  try {
    const res = await fetchFn(`${base}/api/public/directory/`, { credentials: "omit" });
    if (!res.ok) return [];
    const data = await res.json();
    return isDirectory(data) ? entriesIn(data, null) : [];
  } catch {
    return [];
  }
}

/** The overview is for guests (and the whoami error state), never for signed-in users or while loading. */
export function showGuestDirectory(state: "loading" | "error" | "guest" | "user"): boolean {
  return state === "guest" || state === "error";
}
