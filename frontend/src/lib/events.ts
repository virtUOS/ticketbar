// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event status names, the lifecycle actions per status and form helpers. */
import type { EventStatus } from "../api/types";
import { fieldError, type Translate } from "./errors";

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
  "quotas:required": "Add at least one quota.",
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

/** Keys of `current` whose value differs from `initial` (for PATCH). */
export function changedFields<T extends object>(initial: T, current: T): Partial<T> {
  const out: Partial<T> = {};
  for (const key of Object.keys(current) as (keyof T)[]) {
    if (current[key] !== initial[key]) out[key] = current[key];
  }
  return out;
}

/** Event title in the UI language, German as fallback. */
export function eventTitle(e: { title_de: string; title_en: string }, lang: string): string {
  return (lang.startsWith("en") && e.title_en) || e.title_de;
}
