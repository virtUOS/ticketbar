// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Translated content fields (`*_de`/`*_en`) for display. */

/** The value in the UI language, else the other one (empty counts as missing). */
export function localized(de: string | null | undefined, en: string | null | undefined, lang: string): string {
  const [first, second] = lang.startsWith("en") ? [en, de] : [de, en];
  return first || second || "";
}
