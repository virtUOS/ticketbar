// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Preview tokens are valid for 60 minutes; renew them after 50. */
export const PREVIEW_TOKEN_MAX_AGE_MS = 50 * 60 * 1000;

export function previewTokenStale(fetchedAt: number, now: number): boolean {
  return now - fetchedAt >= PREVIEW_TOKEN_MAX_AGE_MS;
}
