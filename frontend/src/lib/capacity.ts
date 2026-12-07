// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { Quota, QuotaInput, QuotaWhenFull } from "../api/types";

/** The "Participation" card of the event overview: total seats over one silent default quota. */
export type CapacityForm = { seats: string; acceptance: "auto" | "review"; when_full: QuotaWhenFull };

/** Simple: public, no opening/closing time, acceptance auto or review, no release. */
export function isSimple(q: Quota): boolean {
  return q.access === "public" && q.opens_at === null && q.closes_at === null
    && (q.acceptance === "auto" || q.acceptance === "review") && q.release_to === null;
}

export function capacityMode(
  quotas: readonly Quota[],
): { kind: "simple"; quota: Quota | null } | { kind: "split"; seats: number; count: number } {
  if (quotas.length === 0) return { kind: "simple", quota: null };
  if (quotas.length === 1 && isSimple(quotas[0])) return { kind: "simple", quota: quotas[0] };
  return { kind: "split", seats: quotas.reduce((sum, q) => sum + q.seats, 0), count: quotas.length };
}

export function capacityForm(quota: Quota | null): CapacityForm {
  if (!quota) return { seats: "", acceptance: "auto", when_full: "waitlist" };
  return {
    seats: String(quota.seats),
    acceptance: quota.acceptance === "review" ? "review" : "auto",
    when_full: quota.when_full,
  };
}

export function sameCapacity(a: CapacityForm, b: CapacityForm): boolean {
  return a.seats.trim() === b.seats.trim() && a.acceptance === b.acceptance && a.when_full === b.when_full;
}

/** Request body for saving the card; null when there is nothing to create. */
export function capacityInput(form: CapacityForm, quota: Quota | null, name: string): QuotaInput | null {
  const empty = form.seats.trim() === "";
  if (!quota && empty) return null;
  // "" is sent as-is so the API names the field (like EventQuotas.toInput).
  const seats = (empty ? "" : Number(form.seats)) as number;
  if (!quota) {
    return { name, seats, access: "public", acceptance: form.acceptance, when_full: form.when_full, position: 0 };
  }
  return { seats, acceptance: form.acceptance, when_full: form.when_full };
}
