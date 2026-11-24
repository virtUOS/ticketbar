// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** E-mail addresses typed or pasted into a text field, e.g. for personal invitation codes. */

// Deliberately simple: one "@", something before it, a dot in the domain. The server validates strictly.
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Splits on newlines, commas, semicolons and whitespace; trims, lower-cases and removes
 *  duplicates (first occurrence wins). Entries that are not addresses go to `invalid`. */
export function parseEmails(text: string): { emails: string[]; invalid: string[] } {
  const emails = new Set<string>();
  const invalid = new Set<string>();
  for (const raw of text.split(/[\s,;]+/)) {
    const value = raw.trim().toLowerCase();
    if (!value) continue;
    (EMAIL.test(value) ? emails : invalid).add(value);
  }
  return { emails: [...emails], invalid: [...invalid] };
}
