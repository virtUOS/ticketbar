// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Types, validation and result texts of the public registration form.
 *  Pure functions; texts are English i18n keys, translated where rendered. */
import type { Lang } from "../i18n";
import type { UniProof } from "./uniLogin";

export type Question = {
  id: number;
  label: string;
  kind: "choice" | "multi" | "bool" | "text";
  /** Stored values (German); sent back unchanged. */
  options: string[];
  /** Display text per option in the active language, same positions as `options`. */
  option_labels: string[];
  hint: string;
  required: boolean;
  /** Choice/multi only: offers a free-text "Other" entry. */
  allow_other?: boolean;
  /** My-registration only: the saved answer (null = none). */
  answer?: AnswerValue;
  /** My-registration only: sent as a follow-up and not yet answered. */
  open?: boolean;
};

/** Display text of an option value; the value itself when there is no label. */
export function optionLabel(question: Question, value: string): string {
  const i = question.options.indexOf(value);
  return (i >= 0 && question.option_labels?.[i]) || value;
}

export type EventState = "open" | "waitlist" | "full" | "closed" | "not_yet";

export type PublicEvent = {
  slug: string;
  organizer: { slug: string; name: string };
  title: string;
  summary: string;
  /** Sanitized HTML (nh3 in the backend). */
  description: string;
  starts_at: string | null;
  ends_at: string | null;
  days?: { starts_at: string; ends_at: string }[];
  location_line: string;
  directions: string;
  accessibility: string;
  map_url: string;
  contact_email: string;
  /** Published public info pages, in order. */
  pages?: { slug: string; title: string }[];
  /** True when the program is published and has at least one visible item. */
  program?: boolean;
  max_companions: number;
  require_email_verification: boolean;
  registration_open: boolean;
  state: EventState;
  /** Like `state`, for the university-only quotas. */
  uni_state: EventState;
  opens_at: string | null;
  questions: Question[];
  quotas: { name: string; state: string }[];
};

export type CodeInfo = {
  event_slug: string;
  event_title: string;
  quota_name: string;
  /** Event-level: published, inside the window, not started. Ignores public quotas. */
  registration_open: boolean;
  /** The code's quota also needs a university login. */
  uni_only: boolean;
};
export type RegisterResult = { status: string; email_verification_required: boolean };

/** Answer per question id: string (choice/text), string[] (multi), boolean|null (bool). */
export type AnswerValue = string | string[] | boolean | null;

export type FormValues = {
  title: string;
  firstName: string;
  lastName: string;
  email: string;
  companions: string;
  companionNames: string;
  answers: Record<string, AnswerValue>;
  code: string;
  /** Honeypot. */
  website: string;
};

export const TEXT_MAX_LENGTH = 2000;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function emptyValues(event: PublicEvent, code: string, proof: UniProof | null = null): FormValues {
  const answers: Record<string, AnswerValue> = {};
  for (const q of event.questions) {
    answers[String(q.id)] = q.kind === "multi" ? [] : q.kind === "bool" ? null : "";
  }
  const values = { title: "", firstName: "", lastName: "", email: "", companions: "0", companionNames: "", answers, code, website: "" };
  return proof ? prefillFromProof(values, proof) : values;
}

/** Takes over the login's e-mail; first and last name only where still empty. */
export function prefillFromProof(values: FormValues, proof: UniProof): FormValues {
  return {
    ...values,
    firstName: values.firstName.trim() ? values.firstName : proof.first_name,
    lastName: values.lastName.trim() ? values.lastName : proof.last_name,
    email: proof.email,
  };
}

function blank(value: AnswerValue | undefined): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value === "string") return value.trim() === "";
  if (Array.isArray(value)) return value.length === 0;
  return false; // a boolean is always an answer
}

/** Errors by field key ("firstName", "lastName", "email", "companions", "q<id>"); values are English i18n keys. */
export function validate(values: FormValues, event: PublicEvent): Record<string, string> {
  const errors: Record<string, string> = {};
  if (!values.firstName.trim()) errors.firstName = "Please enter your first name.";
  if (!values.lastName.trim()) errors.lastName = "Please enter your last name.";
  if (!values.email.trim()) errors.email = "Please enter your e-mail address.";
  else if (!EMAIL.test(values.email.trim())) errors.email = "Please enter a valid e-mail address.";
  if (event.max_companions > 0) {
    const raw = values.companions.trim() || "0";
    const n = Number(raw);
    if (!/^\d+$/.test(raw) || !Number.isInteger(n)) errors.companions = "Please enter a whole number, 0 or more.";
    else if (n > event.max_companions) errors.companions = "You have entered too many companions.";
  }
  for (const q of event.questions) {
    const value = values.answers[String(q.id)];
    if (q.required && blank(value)) errors[`q${q.id}`] = "Please answer this question.";
    else if (q.kind === "text" && typeof value === "string" && value.length > TEXT_MAX_LENGTH) {
      errors[`q${q.id}`] = "This answer is too long.";
    }
  }
  return errors;
}

/** Request body for `register()`; empty optional answers are left out. With a
 *  university login the e-mail is the login's. */
export function buildBody(
  values: FormValues,
  event: PublicEvent,
  lang: Lang,
  proof: UniProof | null = null,
): Record<string, unknown> {
  const answers: Record<string, AnswerValue> = {};
  for (const q of event.questions) {
    const value = values.answers[String(q.id)];
    if (blank(value)) continue;
    answers[String(q.id)] = typeof value === "string" && q.kind === "text" ? value.trim() : value;
  }
  const withCompanions = event.max_companions > 0;
  return {
    title: values.title.trim(),
    first_name: values.firstName.trim(),
    last_name: values.lastName.trim(),
    email: proof ? proof.email : values.email.trim(),
    companions: withCompanions ? Number(values.companions.trim() || "0") : 0,
    companion_names: withCompanions ? values.companionNames : "",
    answers,
    language: lang,
    code: values.code,
    website: values.website,
  };
}

/** Server field names to form field keys. */
const SERVER_FIELDS: Record<string, string> = {
  title: "title",
  first_name: "firstName",
  last_name: "lastName",
  email: "email",
  companions: "companions",
  companion_names: "companions",
};

const REQUIRED_TEXTS: Record<string, string> = {
  firstName: "Please enter your first name.",
  lastName: "Please enter your last name.",
  email: "Please enter your e-mail address.",
};

/** Message (English i18n key) for one server error code on a form field. */
function serverMessage(field: string, code: string | undefined): string {
  if (code === "required" && REQUIRED_TEXTS[field]) return REQUIRED_TEXTS[field];
  if (code === "max_length") return "This entry is too long.";
  if (code === "invalid" && field === "email") return "Please enter a valid e-mail address.";
  return "Please check this entry.";
}

/** Maps a server `invalid` response (error codes per field) onto form fields.
 *  `general` is true when some field could not be mapped (the summary then
 *  shows the general text). */
export function fieldErrorsFromServer(serverFields: Record<string, string[]> | undefined): {
  fields: Record<string, string>;
  general: boolean;
} {
  const fields: Record<string, string> = {};
  let general = false;
  for (const [key, codes] of Object.entries(serverFields ?? {})) {
    const target = SERVER_FIELDS[key];
    if (target) fields[target] = serverMessage(target, codes?.[0]);
    else general = true;
  }
  return { fields, general };
}

const VERIFY_NOTE = "Please confirm your e-mail address – we have sent you an e-mail.";

/** Title and body (English i18n keys) shown after a successful registration. */
export function resultMessage(status: string, verification: boolean): { title: string; body: string } {
  if (status === "confirmed") {
    return {
      title: "You are registered",
      body: verification
        ? "Your place is reserved. Please confirm your e-mail address – we have sent you an e-mail."
        : "Your place is reserved. We have sent you a confirmation by e-mail.",
    };
  }
  if (status === "waitlisted") {
    return {
      title: "You are on the waiting list",
      body: verification
        ? "You will be notified if a place becomes free. Please confirm your e-mail address – we have sent you an e-mail."
        : "You will be notified by e-mail if a place becomes free.",
    };
  }
  return {
    title: "Your registration has been received",
    body: verification ? VERIFY_NOTE : "We have sent you a confirmation by e-mail.",
  };
}

/** A quota or event state that still takes registrations (possibly on the waiting list). */
export const AVAILABLE = (state: string) => state === "open" || state === "waitlist";

/** Whether the registration form is shown (always in the preview). The public `state` only knows
 *  public quotas; a valid code for this event decides by the event-level flag.
 *  With a university login, the university quotas the login meets count too.
 *  `_uniState` is not used: it does not say whether the login meets a
 *  quota's rule, `proof.quotas` does (fresher, too). */
export function formVisibility(
  state: EventState,
  invited: boolean,
  codeRegistrationOpen: boolean,
  _uniState: EventState,
  proof: UniProof | null,
  preview = false,
): boolean {
  if (preview) return true;
  if (invited) return codeRegistrationOpen;
  if (AVAILABLE(state)) return true;
  return proof !== null && proof.quotas.some((q) => AVAILABLE(q.state));
}

/** Whether a registration can only end up on the waiting list. */
export function waitlistOnly(state: EventState, proof: UniProof | null): boolean {
  if (state === "open") return false;
  if (proof?.quotas.some((q) => q.state === "open")) return false;
  return state === "waitlist" || (proof?.quotas.some((q) => q.state === "waitlist") ?? false);
}
