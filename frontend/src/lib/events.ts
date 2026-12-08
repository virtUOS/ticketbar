// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event status names, the lifecycle actions per status and form helpers. */
import type { EventStatus } from "../api/types";
import { fieldError, type Translate } from "./errors";
import { formatDateRange } from "./format";
import { localized } from "./i18nFields";

export type EventAction = "publish" | "pause" | "resume" | "end" | "cancel";
export type EventTone = "neutral" | "ok" | "warn" | "muted" | "danger";

// t("Draft") t("Published") t("Paused") t("Ended") t("Cancelled")
const LABELS: Record<EventStatus, string> = {
  draft: "Draft",
  published: "Published",
  paused: "Paused",
  ended: "Ended",
  cancelled: "Cancelled",
};
const TONES: Record<EventStatus, EventTone> = {
  draft: "neutral",
  published: "ok",
  paused: "warn",
  ended: "muted",
  cancelled: "danger",
};

export const EVENT_STATUSES = Object.keys(LABELS) as EventStatus[];

export function eventStatusLabel(status: EventStatus, t: Translate): string {
  return t(LABELS[status]);
}

export function eventStatusTone(status: EventStatus): EventTone {
  return TONES[status];
}

/** Status changes offered for the current status (copy, lock and delete are separate). */
export function lifecycleActions(status: EventStatus): EventAction[] {
  switch (status) {
    case "draft":
      return ["publish"];
    case "published":
      return ["pause", "end", "cancel"];
    case "paused":
      return ["resume", "end", "cancel"];
    default:
      return [];
  }
}

/** `not_publishable` (field, code) pairs → what is missing. */
const PUBLISH_PROBLEMS: Record<string, string> = {
  "quotas:required": "Enter the total number of seats in the overview.",
  "days:required": "Set the date and time.",
  "starts_at:in_past": "The start lies in the past. Please choose a future date.",
};

/** The missing items of a `not_publishable` error as sentences. */
export function publishProblems(fields: Record<string, string[]> | undefined, t: Translate): string[] {
  const out: string[] = [];
  for (const [name, codes] of Object.entries(fields ?? {})) {
    for (const code of codes) {
      const known = PUBLISH_PROBLEMS[`${name}:${code}`];
      out.push(known ? t(known) : `${name}: ${fieldError({ [name]: [code] }, name, t)}`);
    }
  }
  return out;
}

/** Date range of an event, or "Date open" for a draft without days. */
export function eventDateLabel(
  e: { starts_at: string | null; ends_at: string | null }, lang: string, t: Translate,
): string {
  return e.starts_at && e.ends_at ? formatDateRange(e.starts_at, e.ends_at, lang) : t("Date open");
}

/** Keys of `current` whose value differs from `initial` (for PATCH). */
export function changedFields<T extends object>(initial: T, current: T): Partial<T> {
  const out: Partial<T> = {};
  for (const key of Object.keys(current) as (keyof T)[]) {
    if (current[key] !== initial[key]) out[key] = current[key];
  }
  return out;
}

/** Event title in the UI language, the other language as fallback. */
export function eventTitle(e: { title_de: string | null; title_en: string | null }, lang: string): string {
  return localized(e.title_de, e.title_en, lang);
}

/** Text to type before deleting (same rule as the backend's `delete_confirmation`):
 *  German title, else English title, else the slug. */
export function deleteConfirmation(e: { title_de: string | null; title_en: string | null; slug: string }): string {
  return e.title_de || e.title_en || e.slug;
}

/** Copy is offered on any event, cancelled ones included, except to non-admins
 *  on a locked event; the user must be allowed to create events for the organizer. */
export function mayCopyEvent(
  e: { locked_by_admin: boolean; organizer: { slug: string } },
  isAdmin: boolean,
  creatableSlugs: readonly string[],
): boolean {
  if (e.locked_by_admin && !isAdmin) return false;
  return isAdmin || creatableSlugs.includes(e.organizer.slug);
}
