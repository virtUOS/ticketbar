// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Seat usage of a quota (numbers count seats: the person plus companions). */
import type { QuotaUsage } from "../api/types";

export interface UsageSegments {
  confirmed: number;
  pending: number;
  free: number;
  /** Held seats beyond the quota's seats (e.g. after seats were released elsewhere). */
  overflow: number;
}

/** Confirmed, provisional (pending) and free seats; the waiting list holds no seat. */
export function usageSegments(quota: QuotaUsage & { seats: number }): UsageSegments {
  const held = quota.confirmed + quota.pending;
  return {
    confirmed: quota.confirmed,
    pending: quota.pending,
    free: Math.max(quota.seats - held, 0),
    overflow: Math.max(held - quota.seats, 0),
  };
}

/** Seats of everyone still registered (holding a seat or waiting), over all quotas. */
export function activeTotal(quotas: readonly QuotaUsage[]): number {
  return quotas.reduce((sum, q) => sum + q.held + q.waitlisted, 0);
}
