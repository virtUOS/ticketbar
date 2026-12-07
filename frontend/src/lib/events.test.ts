// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { formatDateRange } from "./format";
import de from "../locales/de/translation.json";
import {
  changedFields, deleteConfirmation, eventStatusLabel, eventStatusTone, eventTitle, lifecycleActions,
  eventDateLabel, mayCopyEvent, publishProblems,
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
      "Geben Sie in der Übersicht die Plätze insgesamt an.",
      "Der Beginn liegt in der Vergangenheit. Bitte wählen Sie einen künftigen Termin.",
    ]);
  });
  it("asks for the total seats when there is no quota", () => {
    expect(publishProblems({ quotas: ["required"] }, tEn)).toEqual(["Enter the total number of seats in the overview."]);
  });
  it("falls back to the field error texts for unknown pairs", () => {
    expect(publishProblems({ title_de: ["required"] }, tEn)).toEqual(["title_de: This field is required."]);
    expect(publishProblems(undefined, tEn)).toEqual([]);
  });
});

describe("publishProblems days", () => {
  it("names the missing date", () => {
    expect(publishProblems({ days: ["required"] }, tDe)).toEqual(["Legen Sie Datum und Uhrzeit fest."]);
  });
});

describe("eventDateLabel", () => {
  it("says the date is open without dates", () => {
    expect(eventDateLabel({ starts_at: null, ends_at: null }, "de", tDe)).toBe("Datum offen");
  });
  it("formats the range with dates", () => {
    const e = { starts_at: "2027-03-01T09:00:00Z", ends_at: "2027-03-01T11:00:00Z" };
    expect(eventDateLabel(e, "de", tDe)).toBe(formatDateRange(e.starts_at, e.ends_at, "de"));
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

  it("falls back to English when the German title is empty", () => {
    expect(eventTitle({ title_de: "", title_en: "Day" }, "de")).toBe("Day");
  });
});

describe("deleteConfirmation", () => {
  it("is the German title, else the English one, else the slug", () => {
    expect(deleteConfirmation({ title_de: "Tag", title_en: "Day", slug: "tag" })).toBe("Tag");
    expect(deleteConfirmation({ title_de: "", title_en: "Day", slug: "tag" })).toBe("Day");
    expect(deleteConfirmation({ title_de: "", title_en: "", slug: "tag" })).toBe("tag");
  });
});

describe("mayCopyEvent", () => {
  const event = { locked_by_admin: false, status: "cancelled" as const, organizer: { slug: "hoi" } };
  it("allows copying cancelled events for creators and admins", () => {
    expect(mayCopyEvent(event, false, ["hoi"])).toBe(true);
    expect(mayCopyEvent(event, true, [])).toBe(true);
    expect(mayCopyEvent(event, false, ["km"])).toBe(false);
  });

  it("blocks copying a locked event for non-admins only", () => {
    const locked = { ...event, locked_by_admin: true };
    expect(mayCopyEvent(locked, false, ["hoi"])).toBe(false);
    expect(mayCopyEvent(locked, true, [])).toBe(true);
  });
});
