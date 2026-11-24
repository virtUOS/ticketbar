// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Participant status as badge (spec §6.3 names); waiting list with position. */
import { useTranslation } from "react-i18next";
import type { RegistrationStatus } from "../api/types";
import { isActive, statusLabel, statusTone } from "../lib/status";
import { Badge } from "./ui";

export function StatusBadge({
  status,
  emailUnverified = false,
  waitlistPosition,
}: {
  status: RegistrationStatus;
  emailUnverified?: boolean;
  waitlistPosition?: number | null;
}) {
  const { t } = useTranslation();
  const unverified = emailUnverified && isActive(status);
  let label = statusLabel(status, emailUnverified, t);
  if (!unverified && status === "waitlisted" && waitlistPosition != null) {
    label = t("Waiting list (position {{n}})", { n: waitlistPosition });
  }
  return <Badge tone={unverified ? "warn" : statusTone(status)}>{label}</Badge>;
}
