// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { createInstance } from "i18next";
import { describe, expect, it } from "vitest";
import de from "./de/translation.json";
import en from "./en/translation.json";

// Same lookup rules as `initI18n` from @basicbar/ui (English source text as key).
const i18n = createInstance();
await i18n.init({
  resources: { de: { translation: de }, en: { translation: en } },
  fallbackLng: "en",
  keySeparator: false,
  nsSeparator: false,
  interpolation: { escapeValue: false },
  returnEmptyString: false,
});

const SUGGESTED = "{{count}} placements suggested. The dashed cards show where they would go; nothing is saved yet.";
const WILL_SEND = "{{count}} e-mails with the current times will be sent.";

describe("plural forms of the planner texts", () => {
  it("German: singular for one, plural otherwise", () => {
    const t = i18n.getFixedT("de");
    expect(t(SUGGESTED, { count: 1 })).toMatch(/^1 Vorschlag\. /);
    expect(t(SUGGESTED, { count: 3 })).toMatch(/^3 Vorschläge\. /);
    expect(t("{{count}} e-mails sent", { count: 1 })).toBe("1 E-Mail verschickt");
    expect(t(WILL_SEND, { count: 2 })).toBe("2 E-Mails mit den aktuellen Zeiten werden verschickt.");
  });
  it("English: singular for one, plural otherwise", () => {
    const t = i18n.getFixedT("en");
    expect(t(SUGGESTED, { count: 1 })).toMatch(/^1 placement suggested\. /);
    expect(t(SUGGESTED, { count: 0 })).toMatch(/^0 placements suggested\. /);
    expect(t("{{count}} e-mails sent", { count: 1 })).toBe("1 e-mail sent");
    expect(t("{{count}} e-mails sent", { count: 4 })).toBe("4 e-mails sent");
    expect(t(WILL_SEND, { count: 1 })).toBe("1 e-mail with the current times will be sent.");
  });
});
