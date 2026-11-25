// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { LANGUAGES, type Lang } from "../i18n";

function supported(value: string | null | undefined): Lang | null {
  const short = (value ?? "").split("-")[0].toLowerCase();
  return (LANGUAGES as readonly string[]).includes(short) ? (short as Lang) : null;
}

/** `?lang=`, else the first supported browser language, else "de". */
export function detectLanguage(search: string, browserLanguages: readonly string[]): Lang {
  const fromQuery = supported(new URLSearchParams(search).get("lang"));
  if (fromQuery) return fromQuery;
  for (const candidate of browserLanguages) {
    const lang = supported(candidate);
    if (lang) return lang;
  }
  return "de";
}

/** `search` with `lang` set (other parameters kept), as "?…". */
export function withLanguage(search: string, lang: Lang): string {
  const params = new URLSearchParams(search);
  params.set("lang", lang);
  return "?" + params.toString();
}
