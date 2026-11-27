// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Wiring for @basicbar/ui's `TranslationFormProvider` (management SPA only). */
import type { TranslateFn } from "@basicbar/ui";
import { translateText } from "./api/manage";

/** Machine-translation draft via our backend (`POST /api/translate/`). */
export const translateContent: TranslateFn = (text, source, target, format) =>
  translateText(text, source, target, format).then((r) => r.translated);
