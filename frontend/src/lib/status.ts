// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Participant status names of spec §6.3 (same names as backend
 *  `mailing/notify.status_label`) and their badge tone. */
import type { RegistrationStatus } from "../api/types";

export type StatusTone = "brand" | "ok" | "warn" | "muted" | "danger";

const ACTIVE: ReadonlySet<RegistrationStatus> = new Set(["pending", "confirmed", "waitlisted"]);

/** Holds or waits for a seat (pending, confirmed, waitlisted). */
export function isActive(status: RegistrationStatus): boolean {
  return ACTIVE.has(status);
}

// t("Confirmed") t("Provisional") t("Waiting list") t("Declined") t("Cancelled")
const LABELS: Record<RegistrationStatus, string> = {
  confirmed: "Confirmed",
  pending: "Provisional",
  waitlisted: "Waiting list",
  rejected: "Declined",
  cancelled: "Cancelled",
};

const TONES: Record<RegistrationStatus, StatusTone> = {
  confirmed: "ok",
  pending: "warn",
  waitlisted: "brand",
  rejected: "danger",
  cancelled: "muted",
};

/** "Email not confirmed" wins for active registrations whose required
 *  double opt-in is still missing. */
export function statusLabel(
  status: RegistrationStatus,
  emailUnverified: boolean,
  t: (key: string) => string,
): string {
  if (emailUnverified && isActive(status)) return t("Email not confirmed");
  return t(LABELS[status]);
}

export function statusTone(status: RegistrationStatus): StatusTone {
  return TONES[status];
}
