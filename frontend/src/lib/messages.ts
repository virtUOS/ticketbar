// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers for the messages to participants (tab "Mitteilungen"). */
import type { MessageCounts, MessageEntry, MessageStatus } from "../api/types";
import type { Translate } from "./errors";

export const MESSAGE_STATUSES: readonly MessageStatus[] = ["confirmed", "pending", "waitlisted"];

export interface MessageTexts {
  subject_de: string;
  subject_en: string;
  body_de: string;
  body_en: string;
}

/** Number of people the message reaches for the chosen statuses. */
export function recipientTotal(counts: MessageCounts, statuses: readonly string[]): number {
  return statuses.reduce((sum, s) => sum + (counts[s as MessageStatus] ?? 0), 0);
}

/** The English field that is missing when the other one is filled (both or none is fine). */
export function englishIncomplete(form: Pick<MessageTexts, "subject_en" | "body_en">): "subject_en" | "body_en" | null {
  const subject = form.subject_en.trim() !== "";
  const body = form.body_en.trim() !== "";
  if (subject && !body) return "body_en";
  if (body && !subject) return "subject_en";
  return null;
}

/** True when German subject and text are both filled in. */
export function germanComplete(form: Pick<MessageTexts, "subject_de" | "body_de">): boolean {
  return form.subject_de.trim() !== "" && form.body_de.trim() !== "";
}

/** "Sending (12 of 23)" while mails are still going out (open_count > 0), else null. */
export function progressLabel(
  entry: Pick<MessageEntry, "sent_count" | "open_count">,
  t: Translate,
): string | null {
  if (entry.open_count <= 0) return null;
  return t("Sending ({{sent}} of {{total}})", {
    sent: entry.sent_count,
    total: entry.sent_count + entry.open_count,
  });
}
