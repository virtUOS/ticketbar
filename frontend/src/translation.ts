// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Wiring for @basicbar/ui's `TranslationFormProvider` (management SPA only). */
import type { TranslateFn } from "@basicbar/ui";
import { ApiError } from "./api/client";
import { translateText } from "./api/manage";
import i18n from "./i18n";
import { errorText } from "./lib/errors";

/** Machine-translation draft via our backend (`POST /api/translate/`). The fields
 *  show a failure's message as is, so it is turned into readable text here. */
export const translateContent: TranslateFn = async (text, source, target, format) => {
  try {
    return (await translateText(text, source, target, format)).translated;
  } catch (err) {
    throw err instanceof ApiError ? new Error(errorText(err.code, i18n.t)) : err;
  }
};
