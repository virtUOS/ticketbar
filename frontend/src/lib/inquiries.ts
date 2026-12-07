// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers for follow-up questions ("Nachfragen"): an event question sent by e-mail
 *  to people who have not answered it yet. */
import type { Event, MessageStatus } from "../api/types";
import { ApiError } from "../api/client";
import { errorMessage, type Translate } from "./errors";

/** Statuses preselected in the send dialog. */
export function defaultInquiryStatuses(): MessageStatus[] {
  return ["confirmed", "waitlisted"];
}

/** "34 of 50 answered". */
export function answeredText(answered: number, base: number, t: Translate): string {
  return t("{{answered}} of {{base}} answered", { answered, base });
}

/** Sending is possible before the event starts and when the team may write to the event
 *  (`readOnly` as in the event context: locked by an admin for non-admins, or cancelled). */
export function canSendInquiry(
  event: Pick<Event, "starts_at">,
  readOnly: boolean,
  now: Date = new Date(),
): boolean {
  return !readOnly && (event.starts_at === null || now.getTime() < new Date(event.starts_at).getTime());
}

/** Error text for sending a follow-up: `no_recipients` says who is excluded (answered or no mail). */
export function inquiryErrorMessage(error: unknown, t: Translate): string {
  if (error instanceof ApiError && error.code === "no_recipients") {
    return t("Nobody to ask: everyone has already answered or cannot receive mail.");
  }
  return errorMessage(error, t);
}
