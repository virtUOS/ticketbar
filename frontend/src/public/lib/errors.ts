// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { TFn } from "../i18n";

/** English texts (= i18n keys) per public error code. */
export const TEXTS: Record<string, string> = {
  already_registered:
    "You are already registered for this event. You will find the link to your registration in the confirmation e-mail.",
  closed: "Registration for this event has ended.",
  no_open_quota: "No places are available for your registration at the moment.",
  full_closed: "This event is full and the waiting list is closed.",
  invalid_answers: "Please check your answers to the questions.",
  too_many_companions: "You have entered too many companions.",
  code_unknown: "This invitation code is not known.",
  code_expired: "This invitation code is no longer valid.",
  code_used_up: "This invitation code has already been used up.",
  code_email_mismatch: "This invitation code was issued for a different e-mail address.",
  expired: "This link is no longer valid.",
  not_verifiable: "This registration can no longer be verified.",
  not_cancellable: "This registration can no longer be cancelled.",
  not_confirmable: "Your attendance could not be saved. Please reload the page.",
  not_answerable: "This question can no longer be answered.",
  not_pending: "This registration is no longer waiting for a decision.",
  submissions_closed: "Contributions can currently not be submitted.",
  not_eligible: "Contributions can only be submitted with a confirmed registration (or a place on the waiting list).",
  submission_limit: "You have reached the maximum number of contributions.",
  not_editable: "This contribution can no longer be changed.",
  preview_expired: "The preview has expired. Please open it again in the management area.",
  not_found: "We could not find this page or registration.",
  invalid_json: "The request could not be processed. Please try again.",
  invalid: "Please check your entries.",
  network: "The server could not be reached. Please check your connection and try again.",
  uni_login_required: "These places are reserved for university members. Please sign in with your university login.",
  uni_rule_mismatch: "Your university login does not entitle you to these places.",
  proof_expired: "Your university login has expired. Please sign in again.",
  proof_no_email:
    "Your university login did not provide an e-mail address, so it cannot be used for a registration.",
};
/** Singular and plural text for the `throttled` code. */
export const THROTTLED_TEXTS = [
  "Too many requests. Please try again in {{minutes}} minute.",
  "Too many requests. Please try again in {{minutes}} minutes.",
] as const;
export const GENERIC = "Something went wrong. Please try again later.";

/** User-facing text for a public API error code; never the raw code. */
export function publicErrorText(code: string, t: TFn, retryAfter?: number): string {
  if (code === "throttled") {
    const minutes = Math.max(1, Math.ceil((retryAfter ?? 60) / 60));
    return t(minutes === 1 ? THROTTLED_TEXTS[0] : THROTTLED_TEXTS[1], { minutes });
  }
  return t(TEXTS[code] ?? GENERIC);
}
