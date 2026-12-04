// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Helpers of the "Beiträge" tab (submitted contributions, team sessions, tracks). */
import type { ContributorInput, ItemInput, ItemStatus } from "../api/types";

/** Mirror of `TRACK_COLORS` in `backend/program/models.py` (the server decides). */
export const TRACK_COLORS = ["red", "blue", "green", "amber", "violet", "teal", "slate", "pink"] as const;
export type TrackColor = (typeof TRACK_COLORS)[number];

/** Swatch classes per track colour (full literals, so Tailwind keeps them). */
export const TRACK_SWATCH: Record<TrackColor, string> = {
  red: "bg-red-500",
  blue: "bg-blue-500",
  green: "bg-green-500",
  amber: "bg-amber-500",
  violet: "bg-violet-500",
  teal: "bg-teal-500",
  slate: "bg-slate-500",
  pink: "bg-pink-500",
};

const MIN_MINUTES = 5;
const MAX_MINUTES = 480;
const MAX_DURATIONS = 10;

/** "20, 45, 90" → [20, 45, 90] (sorted, distinct); null if empty, invalid, outside 5–480 or more than 10. */
export function parseDurations(text: string): number[] | null {
  if (text.trim() === "") return null;
  const values: number[] = [];
  for (const part of text.split(",")) {
    const p = part.trim();
    if (!/^\d+$/.test(p)) return null;
    const n = Number(p);
    if (n < MIN_MINUTES || n > MAX_MINUTES) return null;
    values.push(n);
  }
  const distinct = [...new Set(values)].sort((a, b) => a - b);
  return distinct.length > MAX_DURATIONS ? null : distinct;
}

export function formatDurations(minutes: number[]): string {
  return minutes.join(", ");
}

/** "A (X); B". */
export function formatContributors(list: { name: string; affiliation: string }[]): string {
  return list.map((c) => (c.affiliation ? `${c.name} (${c.affiliation})` : c.name)).join("; ");
}

/** i18n key (English text) of an item status. */
export function statusLabelKey(status: ItemStatus): string {
  return {
    submitted: "Submitted",
    accepted: "Accepted",
    rejected: "Not accepted",
    withdrawn: "Withdrawn",
  }[status];
}

/** A contributor row of the item form; `key` is only for React, `registration` is the existing link. */
export interface ContributorRow {
  key: number | string;
  name: string;
  affiliation: string;
  registration: number | null;
}

/** PATCH body of an item edit: only the keys whose value differs from the initial input (arrays compared
 *  by content), so an edit never resends fields someone else may have changed in the meantime. */
export function itemPatch(initial: ItemInput, next: ItemInput): ItemInput {
  const patch: Record<string, unknown> = {};
  for (const key of Object.keys(next) as (keyof ItemInput)[]) {
    if (JSON.stringify(next[key]) !== JSON.stringify(initial[key])) patch[key] = next[key];
  }
  return patch as ItemInput;
}

/** API payload of the rows: empty rows dropped; `registration` is sent so the server keeps the link. */
export function contributorsPayload(rows: ContributorRow[]): ContributorInput[] {
  return rows
    .filter((c) => c.name.trim() !== "" || c.affiliation.trim() !== "")
    .map((c) => ({ name: c.name, affiliation: c.affiliation, registration: c.registration }));
}
