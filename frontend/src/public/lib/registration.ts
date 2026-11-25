// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "My registration": response type, loading and the pure view rules.
 *  Loading only ever GETs; verifying and cancelling are separate, explicit
 *  POSTs (`api.verify` / `api.cancel`) started by a click, never by this file. */
import { getEvent, getRegistration } from "../api";
import type { Lang, TFn, Vars } from "../i18n";
import type { AnswerValue, PublicEvent } from "./form";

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
  /** Keyed by question id (as string). */
  answers: Record<string, AnswerValue>;
  language: string;
  event: {
    slug: string;
    title: string;
    summary: string;
    starts_at: string;
    ends_at: string;
    location_line: string;
    directions: string;
    accessibility: string;
    map_url: string;
    online_url: string;
    contact_email: string;
  };
};

export type Loaded = { registration: MyRegistration; labels: Record<string, string> };

/** The registration plus the question labels (answers only carry ids; the
 *  labels come from the public event). Both are GETs; a failing label lookup
 *  only means the answers are shown without labels. */
export async function loadRegistration(token: string, lang: Lang): Promise<Loaded> {
  const registration = await getRegistration<MyRegistration>(token, lang);
  let labels: Record<string, string> = {};
  try {
    const event = await getEvent<PublicEvent>(registration.event.slug, lang);
    labels = Object.fromEntries(event.questions.map((q) => [String(q.id), q.label]));
  } catch {
    // Keep the registration usable without labels.
  }
  return { registration, labels };
}

/** Headline of the status (names as in spec §6.3). */
export function statusHeading(reg: MyRegistration): { key: string; vars?: Vars } {
  if (reg.email_unverified) return { key: "E-mail not confirmed" };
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
    verify: reg.email_unverified,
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
