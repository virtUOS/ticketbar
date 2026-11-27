// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "My registration": response type, loading and the pure view rules.
 *  Loading only ever GETs; verifying and cancelling are separate, explicit
 *  POSTs (`api.verify` / `api.cancel`) started by a click, never by this file. */
import { getRegistration } from "../api";
import type { Lang, TFn, Vars } from "../i18n";
import type { AnswerValue } from "./form";

export type RegistrationMessage = { id: number; subject: string; body: string; created_at: string };

export type MyRegistration = {
  status: string;
  email_unverified: boolean;
  /** Only for waitlisted, verified registrations. */
  waitlist_position: number | null;
  can_cancel: boolean;
  name: string;
  email: string;
  companions: number;
  companion_names: string;
  /** With labels, in question order. */
  answers: { question_id: number; label: string; value: AnswerValue }[];
  language: string;
  /** In the registration's language, newest first. */
  messages: RegistrationMessage[];
  event: {
    slug: string;
    title: string;
    summary: string;
    starts_at: string;
    ends_at: string;
    days?: { starts_at: string; ends_at: string }[];
    location_line: string;
    directions: string;
    accessibility: string;
    map_url: string;
    online_url: string;
    contact_email: string;
  };
};

/** One GET; verifying and cancelling are never triggered from here. */
export const loadRegistration = (token: string, lang: Lang) => getRegistration<MyRegistration>(token, lang);

/** Statuses in which an unconfirmed e-mail address still matters. */
const LIVE = ["pending", "confirmed", "waitlisted"];
export const mailUnverified = (reg: MyRegistration) => reg.email_unverified && LIVE.includes(reg.status);

/** Headline of the status (names as in spec §6.3). */
export function statusHeading(reg: MyRegistration): { key: string; vars?: Vars } {
  if (mailUnverified(reg)) return { key: "E-mail not confirmed" };
  switch (reg.status) {
    case "confirmed":
      return { key: "Confirmed" };
    case "pending":
      return { key: "Provisional" };
    case "waitlisted":
      return reg.waitlist_position != null
        ? { key: "Waiting list (place {{n}})", vars: { n: reg.waitlist_position } }
        : { key: "Waiting list" };
    case "rejected":
      return { key: "Declined" };
    default:
      return { key: "Cancelled" };
  }
}

/** Which buttons and links the page offers. */
export function actionsFor(reg: MyRegistration) {
  const confirmed = reg.status === "confirmed" && !reg.email_unverified;
  return {
    verify: mailUnverified(reg),
    calendar: confirmed,
    onlineLink: confirmed && reg.event.online_url !== "",
    cancel: reg.can_cancel,
  };
}

export function formatAnswer(value: AnswerValue, t: TFn | ((key: string) => string)): string {
  if (typeof value === "boolean") return t(value ? "Yes" : "No");
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}
