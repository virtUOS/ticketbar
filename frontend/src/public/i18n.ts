// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Minimal i18n for the public bundle: plain JSON dictionaries (English text
 *  is the key, like in the admin SPA) and {{var}} interpolation. i18next is
 *  deliberately not used here (bundle budget). */
import de from "./locales/de.json";
import en from "./locales/en.json";

export const LANGUAGES = ["de", "en"] as const;
export type Lang = (typeof LANGUAGES)[number];
export type Vars = Record<string, string | number>;
export type TFn = (key: string, vars?: Vars) => string;

const DICTIONARIES: Record<Lang, Record<string, string>> = { de, en };

export function translate(lang: Lang, key: string, vars?: Vars): string {
  // English is the key itself, so only German needs a lookup; a missing
  // German entry falls back to the English text (and en.json may override).
  const text = DICTIONARIES[lang][key] ?? key;
  if (!vars) return text;
  return text.replace(/\{\{\s*(\w+)\s*\}\}/g, (m, name: string) =>
    name in vars ? String(vars[name]) : m,
  );
}

export function makeT(lang: Lang): TFn {
  return (key, vars) => translate(lang, key, vars);
}
