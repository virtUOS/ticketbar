// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import de from "../locales/de/translation.json";
import {
  changedFields, eventStatusLabel, eventStatusTone, eventTitle, lifecycleActions, publishProblems,
} from "./events";

const tDe = (key: string) => (de as Record<string, string>)[key] ?? key;
const tEn = (key: string) => key;

describe("lifecycleActions", () => {
  it.each([
    ["draft", ["publish"]],
    ["published", ["pause", "end", "cancel"]],
    ["paused", ["resume", "end", "cancel"]],
    ["ended", []],
    ["cancelled", []],
  ] as const)("%s → %j", (status, actions) => {
    expect(lifecycleActions(status)).toEqual(actions);
  });
});

describe("eventStatusLabel / eventStatusTone", () => {
  it.each([
    ["draft", "Entwurf", "neutral"],
    ["published", "Veröffentlicht", "ok"],
    ["paused", "Pausiert", "warn"],
    ["ended", "Beendet", "muted"],
    ["cancelled", "Abgesagt", "danger"],
  ] as const)("%s → %s", (status, german, tone) => {
    expect(eventStatusLabel(status, tDe)).toBe(german);
    expect(eventStatusTone(status)).toBe(tone);
  });
});

describe("publishProblems", () => {
  it("names each missing item in German", () => {
    expect(publishProblems({ quotas: ["required"], starts_at: ["in_past"] }, tDe)).toEqual([
      "Legen Sie mindestens ein Kontingent an.",
      "Der Beginn liegt in der Vergangenheit. Bitte wählen Sie einen künftigen Termin.",
    ]);
  });
  it("falls back to the field error texts for unknown pairs", () => {
    expect(publishProblems({ title_de: ["required"] }, tEn)).toEqual(["title_de: This field is required."]);
    expect(publishProblems(undefined, tEn)).toEqual([]);
  });
});

describe("changedFields", () => {
  it("returns only the differing keys", () => {
    expect(changedFields({ a: "x", b: 1, c: null }, { a: "x", b: 2, c: "y" })).toEqual({ b: 2, c: "y" });
    expect(changedFields({ a: "x" }, { a: "x" })).toEqual({});
  });
});

describe("eventTitle", () => {
  it("uses English when asked and present, else German", () => {
    expect(eventTitle({ title_de: "Tag", title_en: "Day" }, "en")).toBe("Day");
    expect(eventTitle({ title_de: "Tag", title_en: "" }, "en")).toBe("Tag");
    expect(eventTitle({ title_de: "Tag", title_en: "Day" }, "de")).toBe("Tag");
  });
});
