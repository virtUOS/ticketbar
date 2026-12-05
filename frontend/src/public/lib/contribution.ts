// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Contribution submissions ("Beiträge") under "My registration": types,
 *  the form draft and the pure rules (client pre-check, request body). */
import type { TFn } from "../i18n";

export const TITLE_MAX = 200;
export const ABSTRACT_MAX = 3000;
export const NAME_MAX = 200;
export const AFFILIATION_MAX = 200;
export const MAX_CONTRIBUTORS = 10;

export type ContributionStatus = "submitted" | "accepted" | "rejected" | "withdrawn";
export type Person = { name: string; affiliation: string };
/** A listed contributor; `own` marks the submitter's row (found by registration, not position). */
export type ListedPerson = Person & { own: boolean };

export type ContributionItem = {
  id: number;
  title: string;
  abstract: string;
  duration_minutes: number;
  track: number | null;
  status: ContributionStatus;
  /** In the team's order; the submitter's row is marked `own` (the team may have removed it). */
  contributors: ListedPerson[];
  can_edit: boolean;
  can_withdraw: boolean;
  /** Where and when the item runs, once the team has placed it and told the submitter. */
  placement: ContributionPlacement | null;
};

/** Times are "HH:MM" in Europe/Berlin; the room name is in the registration's language. */
export type ContributionPlacement = {
  date: string;
  start: string;
  end: string;
  room: string | null;
  plenary: boolean;
};

export type Submissions = {
  open: boolean;
  reason: string | null;
  limit: number | null;
  remaining: number | null;
  durations: number[];
  hint: string;
  tracks: { id: number; name: string }[];
  items: ContributionItem[];
};

export type ContributionDraft = {
  title: string;
  abstract: string;
  duration: number | null;
  track: number | null;
  /** The submitter's own affiliation (the name comes from the registration). */
  affiliation: string;
  /** Further contributors. */
  contributors: Person[];
  consent: boolean;
};

export const emptyContribution = (durations: number[]): ContributionDraft => ({
  title: "",
  abstract: "",
  duration: durations[0] ?? null,
  track: null,
  affiliation: "",
  contributors: [],
  // Consent is never prefilled, also not when editing.
  consent: false,
});

export const draftFromItem = (item: ContributionItem): ContributionDraft => ({
  title: item.title,
  abstract: item.abstract,
  duration: item.duration_minutes,
  track: item.track,
  affiliation: item.contributors.find((p) => p.own)?.affiliation ?? "",
  contributors: item.contributors.filter((p) => !p.own).map(({ name, affiliation }) => ({ name, affiliation })),
  consent: false,
});

const blankRow = (p: Person) => !p.name.trim() && !p.affiliation.trim();

/** Error code per field key (`title`, `abstract`, `duration_minutes`, `consent`,
 *  `affiliation`, and `contributor-<row>` for each further person). */
export function draftErrors(d: ContributionDraft): Record<string, string> {
  const errors: Record<string, string> = {};
  const title = d.title.trim();
  if (!title) errors.title = "required";
  else if (title.length > TITLE_MAX) errors.title = "max_length";
  if (d.abstract.trim().length > ABSTRACT_MAX) errors.abstract = "max_length";
  if (d.duration === null) errors.duration_minutes = "required";
  if (d.affiliation.trim().length > AFFILIATION_MAX) errors.affiliation = "max_length";
  d.contributors.forEach((p, i) => {
    if (blankRow(p)) return; // dropped by toPayload
    if (!p.name.trim()) errors[`contributor-${i}`] = "required";
    else if (p.name.trim().length > NAME_MAX || p.affiliation.trim().length > AFFILIATION_MAX)
      errors[`contributor-${i}`] = "max_length";
  });
  if (!d.consent) errors.consent = "consent_required";
  return errors;
}

/** Request body; empty rows of further contributors are dropped. */
export function toPayload(d: ContributionDraft) {
  return {
    title: d.title.trim(),
    abstract: d.abstract.trim(),
    duration_minutes: d.duration,
    track: d.track,
    affiliation: d.affiliation.trim(),
    contributors: d.contributors
      .filter((p) => !blankRow(p))
      .map((p) => ({ name: p.name.trim(), affiliation: p.affiliation.trim() })),
    consent: d.consent,
  };
}

/** English texts (= i18n keys) per field error code. */
export const FIELD_TEXTS: Record<string, string> = {
  required: "Please fill in this field.",
  max_length: "This entry is too long.",
  invalid: "This entry is not valid.",
  consent_required: "Please confirm the consent.",
  too_many: "You have entered too many further persons.",
};

/** English texts per `reason` of a closed submission block. */
export const REASON_TEXTS: Record<string, string> = {
  submissions_closed: "Contributions can currently not be submitted.",
  not_eligible: "Contributions can only be submitted with a confirmed registration (or a place on the waiting list).",
  submission_limit: "You have reached the maximum number of contributions.",
};

export const STATUS_TEXTS: Record<ContributionStatus, string> = {
  submitted: "Submitted",
  accepted: "Accepted",
  rejected: "Not accepted",
  withdrawn: "Withdrawn",
};

export const fieldErrorText = (code: string, t: TFn) => t(FIELD_TEXTS[code] ?? FIELD_TEXTS.invalid);

/** Server `fields` ({field: [codes]}) as one code per field; other keys pass through. */
export function serverFieldErrors(fields?: Record<string, string[]>): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, codes] of Object.entries(fields ?? {})) if (codes?.[0]) out[key] = codes[0];
  return out;
}
