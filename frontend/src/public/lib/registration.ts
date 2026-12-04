// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "My registration": response type, loading and the pure view rules.
 *  Loading only ever GETs; verifying and cancelling are separate, explicit
 *  POSTs (`api.verify` / `api.cancel`) started by a click, never by this file. */
import { getRegistration } from "../api";
import { formatDateTime } from "./format";
import type { Lang, TFn, Vars } from "../i18n";
import type { AnswerValue, Question } from "./form";
import type { Submissions } from "./contribution";

export type RegistrationMessage = { id: number; subject: string; body: string; created_at: string };

export type CalendarLink = { day: number | null; google: string; outlook: string };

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
  /** Questions visible to this person, in order. */
  questions: Question[];
  can_answer: boolean;
  language: string;
  /** In the registration's language, newest first. */
  messages: RegistrationMessage[];
  /** Attendance confirmation ("Kommen Sie noch?"). */
  attendance: { due_at: string | null; confirmed_at: string | null; can_confirm: boolean };
  /** Empty unless confirmed with a verified mail; `day` is null for one-day events. */
  calendar_links: CalendarLink[];
  /** Participant-only info pages; empty unless confirmed on a public, unlocked event. */
  pages: { slug: string; title: string }[];
  /** Contribution submissions; null when the event has none (and the person no items). */
  submissions: Submissions | null;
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
export function statusHeading(reg: MyRegistration, lang: string = "de"): { key: string; vars?: Vars } {
  if (mailUnverified(reg)) return { key: "E-mail not confirmed" };
  switch (reg.status) {
    case "confirmed":
      if (reg.attendance.confirmed_at) return { key: "Confirmed – attendance confirmed" };
      if (reg.attendance.can_confirm && reg.attendance.due_at) {
        return {
          key: "Confirmed – please confirm your attendance by {{date}}",
          vars: { date: formatDateTime(reg.attendance.due_at, lang) },
        };
      }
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
    attend: reg.attendance.can_confirm,
  };
}

/** `?attend=1` / `?attend=0` from the mail buttons; only ever read, never a state change. */
export function attendIntent(params: URLSearchParams): "yes" | "no" | null {
  const v = params.get("attend");
  return v === "1" ? "yes" : v === "0" ? "no" : null;
}

/** "Google Calendar" or, for multi-day events, "Google Calendar (Day 2)". */
export function calendarLinkLabel(label: string, link: { day: number | null }, t: TFn): string {
  return link.day == null ? label : `${label} (${t("Day {{n}}", { n: link.day })})`;
}

export function formatAnswer(value: AnswerValue, t: TFn | ((key: string) => string)): string {
  if (typeof value === "boolean") return t(value ? "Yes" : "No");
  if (Array.isArray(value)) return value.join(", ");
  return value ?? "";
}
