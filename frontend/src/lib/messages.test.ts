// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import { englishIncomplete, germanComplete, progressLabel, recipientTotal } from "./messages";

type Opts = Record<string, unknown> | undefined;
const tDe = (key: string, opts?: Opts) =>
  ((de as Record<string, string>)[key] ?? key).replace(/\{\{(\w+)\}\}/g, (_, k: string) => String(opts?.[k] ?? ""));

describe("recipientTotal", () => {
  const counts = { confirmed: 21, pending: 2, waitlisted: 4 };
  it("adds the chosen statuses", () => {
    expect(recipientTotal(counts, ["confirmed", "pending"])).toBe(23);
    expect(recipientTotal(counts, [])).toBe(0);
    expect(recipientTotal(counts, ["waitlisted"])).toBe(4);
  });
});

describe("englishIncomplete", () => {
  it("names the missing English field", () => {
    expect(englishIncomplete({ subject_en: "Hi", body_en: "" })).toBe("body_en");
    expect(englishIncomplete({ subject_en: "", body_en: "Text" })).toBe("subject_en");
    expect(englishIncomplete({ subject_en: "Hi", body_en: "Text" })).toBeNull();
    expect(englishIncomplete({ subject_en: "", body_en: "" })).toBeNull();
  });
  it("counts whitespace as empty", () => {
    expect(englishIncomplete({ subject_en: "Hi", body_en: "  \n " })).toBe("body_en");
    expect(englishIncomplete({ subject_en: "  ", body_en: " " })).toBeNull();
  });
});

describe("germanComplete", () => {
  it("needs subject and text", () => {
    expect(germanComplete({ subject_de: "A", body_de: "B" })).toBe(true);
    expect(germanComplete({ subject_de: "A", body_de: "  " })).toBe(false);
    expect(germanComplete({ subject_de: "", body_de: "B" })).toBe(false);
  });
});

describe("progressLabel", () => {
  it("shows progress while mails are outstanding", () => {
    const label = progressLabel({ sent_count: 12, open_count: 11 }, tDe);
    expect(label).toContain("12");
    expect(label).toContain("23");
    expect(label).toBe("wird verschickt (12 von 23)");
  });
  it("is null when everything was sent", () => {
    expect(progressLabel({ sent_count: 23, open_count: 0 }, tDe)).toBeNull();
  });
  it("is null when recipients dropped out and nothing is open", () => {
    expect(progressLabel({ sent_count: 1, open_count: 0 }, tDe)).toBeNull();
  });
});
