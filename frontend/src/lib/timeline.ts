// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Texts for the timeline of a registration (`registrations.TimelineEntry` kinds and their `data`,
 *  see `registrations/services.py`). Unknown kinds and unexpected data never break the view. */
import type { RegistrationStatus, TimelineEntry } from "../api/types";
import type { Translate } from "./errors";
import { statusLabel } from "./status";

export interface TimelineText {
  title: string;
  /** Short additions, e.g. "manually" or the previous status. */
  details: string[];
  /** The note's text for `note` entries, else null. */
  note: string | null;
}

const STATUSES: ReadonlySet<string> = new Set(["pending", "confirmed", "waitlisted", "rejected", "cancelled"]);

function status(value: unknown, t: Translate): string {
  if (typeof value !== "string") return "?";
  return STATUSES.has(value) ? statusLabel(value as RegistrationStatus, false, t) : value;
}

// t("time") t("place")
const CHANGES: Record<string, string> = { time: "time", place: "place" };

/** `questionLabel` names an event question by id (for the follow-up entries); optional. */
export function describeTimeline(
  entry: TimelineEntry,
  t: Translate,
  questionLabel?: (id: number) => string | undefined,
): TimelineText {
  const data = (entry.data && typeof entry.data === "object" ? entry.data : {}) as Record<string, unknown>;
  const details: string[] = [];
  const previous = () => { if (data.from !== undefined) details.push(t("before: {{status}}", { status: status(data.from, t) })); };
  const codeReturned = () => { if (data.code_returned) details.push(t("invitation code returned")); };
  const result = (title: string): TimelineText => ({ title, details, note: null });

  switch (entry.kind) {
    case "registered":
      if (data.status !== undefined) details.push(t("Status: {{status}}", { status: status(data.status, t) }));
      return result(t("Registered"));
    case "verified":
      return result(t("E-mail address confirmed"));
    case "status_changed":
      if (data.manual) details.push(t("manually"));
      if (data.quota_id !== undefined) details.push(t("moved to another quota"));
      codeReturned();
      return result(t("Status changed: {{from}} → {{to}}", { from: status(data.from, t), to: status(data.to, t) }));
    case "cancelled_by_participant":
      previous();
      codeReturned();
      return result(t("Cancelled by the participant"));
    case "event_cancelled":
      previous();
      return result(t("Event cancelled"));
    case "expired":
      previous();
      codeReturned();
      return result(t("Expired: e-mail address not confirmed in time"));
    case "event_changed": {
      const changes = Array.isArray(data.changes)
        ? data.changes.map((c) => (typeof c === "string" && CHANGES[c] ? t(CHANGES[c]) : String(c)))
        : [];
      return result(changes.length
        ? t("Event changed: {{changes}}", { changes: changes.join(", ") })
        : t("Event changed"));
    }
    case "note":
      return { title: t("Note"), details, note: typeof data.text === "string" ? data.text : "" };
    case "message":
      if (typeof data.subject === "string" && data.subject) details.push(data.subject);
      return result(t("Message"));
    case "inquiry":
    case "answered": {
      const label = typeof data.question_id === "number" ? questionLabel?.(data.question_id) : undefined;
      if (label) details.push(label);
      return result(entry.kind === "inquiry" ? t("Follow-up question sent") : t("Answer given"));
    }
    case "reminder":
      return result(t("Reminder"));
    case "attendance_requested":
      return result(t("Attendance requested"));
    case "attendance_nudged":
      return result(t("Attendance requested again"));
    case "attendance_confirmed":
      return result(t("Attendance confirmed"));
    case "attendance_released":
      return result(t("Seat released (no confirmation)"));
    case "contribution_submitted":
    case "contribution_accepted":
    case "contribution_rejected":
    case "contribution_scheduled": {
      if (typeof data.title === "string" && data.title) details.push(data.title);
      const titles: Record<string, string> = {
        contribution_submitted: t("Contribution submitted"),
        contribution_accepted: t("Contribution accepted (communicated)"),
        contribution_rejected: t("Contribution not accepted (communicated)"),
        contribution_scheduled: t("Contribution scheduled"),
      };
      return result(titles[entry.kind]);
    }
    default:
      return result(entry.kind);
  }
}
