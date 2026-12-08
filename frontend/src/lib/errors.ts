// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Readable texts for the error codes of the management API
 *  (`backend/manage/errors.py`: `{"code": ..., "fields"?: {field: [code, ...]}}`)
 *  and of the API client (`network`, `http_<status>`). English is the i18n key. */
import { ApiError } from "../api/client";

export type Translate = (key: string, options?: Record<string, unknown>) => string;

/** Top-level `code` → English text (the i18n key). */
export const ERROR_TEXTS: Readonly<Record<string, string>> = {
  // Client and transport
  network: "The server could not be reached. Please try again later.",
  invalid_json: "The request could not be read. Please reload the page and try again.",
  method_not_allowed: "This action is not possible here.",
  unsupported_media_type: "The request could not be read. Please reload the page and try again.",
  throttled: "Too many requests. Please wait a moment and try again.",
  too_long: "The text is too long for a translation suggestion.",
  // Access
  forbidden: "You do not have permission for this action.",
  not_found: "The entry was not found. It may have been deleted in the meantime.",
  // Validation
  invalid: "Please check your entries.",
  duplicate: "This entry already exists.",
  blank: "Please fill in the required fields.",
  query_too_short: "Please enter at least 3 characters.",
  // Organizers, venues, members, team
  organizer_in_use: "The organizer still has events (or venues used by events) and cannot be deleted.",
  folder_not_empty: "The folder still contains subfolders or organizers and cannot be deleted.",
  folder_too_deep: "At most three folder levels are possible.",
  folder_cycle: "A folder cannot be moved into itself or one of its subfolders.",
  venue_in_use: "The venue is still used by events and cannot be deleted. You can deactivate it instead.",
  last_admin: "The last admin cannot be removed or changed. Please make someone else an admin first.",
  already_member: "This address already belongs to a member.",
  already_invited: "This address has already been invited by someone else.",
  last_member: "The last team member cannot be removed.",
  invitation_expired: "This invitation has expired. Please ask for a new one.",
  invitation_used: "This invitation has already been used.",
  // Events, quotas, questions, codes
  event_locked: "The event has been locked by an admin and cannot be changed.",
  event_cancelled: "The event has been cancelled and cannot be changed.",
  event_started: "The event has already started.",
  invalid_transition: "This status change is not possible in the event's current status.",
  not_publishable: "The event cannot be published yet. Please check its quotas and dates.",
  confirmation_required: "Please confirm by typing the event's title.",
  seats_below_held: "There cannot be fewer seats than are already taken.",
  quota_in_use: "The quota still has registrations and cannot be deleted.",
  question_in_use: "The question has already been answered and cannot be deleted.",
  question_has_inquiries: "The question was already sent as a follow-up and cannot be deleted.",
  quota_has_waitlist: "This quota has people on its waiting list. University login can only be switched on or its rule changed when the waiting list is empty.",
  quota_not_code: "Invitation codes are only possible for quotas with access by code.",
  slug_conflict: "No unique web address could be created for the event. Please try again.",
  code_unknown: "This invitation code is not valid.",
  code_expired: "This invitation code has expired.",
  code_used_up: "This invitation code has already been used up.",
  code_email_mismatch: "This invitation code belongs to a different e-mail address.",
  page_slug_taken: "This web address is already used by another page of the event.",
  // Registrations
  unverified: "The participant has not confirmed their e-mail address yet.",
  no_seat: "There is no free seat.",
  not_pending: "Only provisional registrations can be accepted or declined.",
  not_confirmable: "The attendance confirmation cannot be recorded for this registration.",
  not_waitlisted: "Only registrations on the waiting list can be offered a seat.",
  not_cancellable: "This registration can no longer be cancelled.",
  invalid_note: "Please enter a note (at most 2000 characters).",
  expired: "The confirmation period has expired.",
  not_verifiable: "This registration cannot be confirmed.",
  already_registered: "This e-mail address is already registered for the event.",
  closed: "Registration is closed.",
  no_open_quota: "There is currently no open quota.",
  full_closed: "The event is fully booked.",
  too_many_companions: "Too many companions.",
  invalid_answers: "Please check the answers to the questions.",
  // Contributions
  decision_notified: "The decision has already been communicated and can no longer be changed.",
  item_is_submission: "Submitted contributions cannot be deleted. Reject them instead.",
  not_editable: "This contribution can no longer be changed.",
  too_many: "There are too many entries.",
  // Program planner
  stale: "Someone else has changed this in the meantime. The plan was reloaded; please try again.",
  not_accepted: "Only accepted contributions can be planned.",
  // Messages
  no_recipients: "Nobody in the chosen groups can receive this message.",
  // Field-level codes that may also arrive as non-field errors
  ends_before_start: "The end must be after the start.",
  past: "The date must be in the future.",
};

/** Field-level codes (DRF/Django and our own) whose wording differs at a field. */
export const FIELD_ERROR_TEXTS: Readonly<Record<string, string>> = {
  required: "This field is required.",
  blank: "This field is required.",
  null: "This field is required.",
  invalid: "Please enter a valid value.",
  unique: "This value is already taken.",
  duplicate: "This entry already exists.",
  max_length: "The text is too long.",
  min_length: "The text is too short.",
  max_value: "The value is too large.",
  min_value: "The value is too small.",
  not_before_request: "The deadline must be after the request, counted in days before the start.",
  invalid_choice: "Please choose a valid option.",
  does_not_exist: "The selected entry does not exist (any more).",
  incorrect_type: "Please enter a valid value.",
  max_digits: "The number is too long.",
  max_decimal_places: "Too many decimal places.",
  date: "Please enter a valid date.",
  datetime: "Please enter a valid date and time.",
  options_required: "Please add at least two options.",
  options_duplicate: "Each option may appear only once.",
  options_en_mismatch: "Please translate all options or none.",
  options_en_duplicate: "Each English option may appear only once.",
  auto_limit_required: "Please enter a limit for automatic acceptance.",
  auto_limit_range: "The limit must be between 1 and the number of seats.",
  release_target_invalid: "Please choose another quota of this event.",
  allow_other_kind: "Free text is only possible for single or multiple choice questions.",
  slug_reserved: "This web address is reserved. Please choose another one.",
  not_a_day: "Please choose a day of the event.",
  off_grid: "Please choose a time on the planning grid.",
  room_xor_plenary: "Please choose either a room or plenary.",
  break_is_plenary: "A break always belongs to the plenary.",
  release_at_required: "Please enter when the seats are released.",
};

/** Wording of codes that only make sense at one field (`<field>:<code>`). `{{min}}`/`{{max}}` come from
 *  the `options` of `fieldError`. */
const FIELD_SPECIFIC_TEXTS: Readonly<Record<string, string>> = {
  "days:required": "Please enter at least one day.",
  "days:too_many": "At most 14 days.",
  "days:date_range": "Please choose a date between 2000 and 2100.",
  "days:duplicate_date": "Each date only once.",
  "days:start_grid": "Please choose the start time on the 15-minute grid.",
  "days:start_hours": "Start time between {{min}} and {{max}} o'clock.",
  "days:duration_grid": "Please choose the duration in 15-minute steps.",
  "days:duration_range": "Duration between 15 minutes and 12 hours.",
  "submission_durations:required": "Please enter at least one duration.",
  "submission_durations:invalid": "Please enter up to 10 different whole numbers between 5 and 480, separated by commas.",
  "submissions_close_at:invalid": "Submissions must close after they open.",
  "submission_limit:min_value": "The limit must be at least 1.",
  "submission_limit:invalid": "Please enter a whole number of at least 1.",
  "color:invalid": "Please choose one of the colours.",
  "kind:invalid": "The type of an entry cannot be changed.",
  "contributors:too_many": "There are too many contributors.",
  "contributors:required": "Please enter a name for every contributor.",
  "contributors:max_length": "A name or affiliation is too long.",
  "duration_minutes:invalid": "Please enter a duration between 1 and 600 minutes.",
};

const own = (table: Readonly<Record<string, string>>, code: string) =>
  Object.prototype.hasOwnProperty.call(table, code) ? table[code] : undefined;

/** German/English text for a top-level error code, with a generic fallback that keeps the code. */
export function errorText(code: string, t: Translate): string {
  const known = own(ERROR_TEXTS, code);
  if (known) return t(known);
  const http = /^http_(\d{3})$/.exec(code);
  if (http) {
    const status = Number(http[1]);
    if (status === 403 || status === 401) return t(ERROR_TEXTS.forbidden);
    if (status === 404) return t(ERROR_TEXTS.not_found);
    if (status === 429) return t(ERROR_TEXTS.throttled);
    if (status >= 500) return t("The server reported an error. Please try again later.");
    return t("The request failed (HTTP {{status}}).", { status });
  }
  return t("Something went wrong ({{code}}).", { code });
}

function fieldCodeText(code: string, t: Translate, name?: string, options?: Record<string, unknown>): string {
  const specific = name === undefined ? undefined : own(FIELD_SPECIFIC_TEXTS, `${name}:${code}`);
  if (specific) return t(specific, options);
  const known = own(FIELD_ERROR_TEXTS, code);
  return known ? t(known) : errorText(code, t);
}

/** Errors of one form field as one text, or undefined (for `<Field error=…>`). */
export function fieldError(
  fields: Record<string, string[]> | undefined,
  name: string,
  t: Translate,
  options?: Record<string, unknown>,
): string | undefined {
  const codes = fields?.[name];
  if (!codes?.length) return undefined;
  return codes.map((c) => fieldCodeText(c, t, name, options)).join(" ");
}

/** `fields` of an `invalid` ApiError, else undefined. */
export function errorFields(error: unknown): Record<string, string[]> | undefined {
  return error instanceof ApiError ? error.fields : undefined;
}

const NON_FIELD = "non_field_errors";

/** Text for any error: ApiErrors by code, plus non-field errors and errors of fields
 *  the form does not show next to an input (`shownFields`). Strings stay as they are. */
export function errorMessage(error: unknown, t: Translate, shownFields: readonly string[] = []): string {
  if (typeof error === "string") return error;
  if (!(error instanceof ApiError)) return error instanceof Error ? error.message : String(error);
  const parts = [errorText(error.code, t)];
  for (const [name, codes] of Object.entries(error.fields ?? {})) {
    if (shownFields.includes(name) || !codes?.length) continue;
    const text = codes.map((c) => fieldCodeText(c, t, name)).join(" ");
    parts.push(name === NON_FIELD ? text : `${name}: ${text}`);
  }
  return parts.join(" ");
}
