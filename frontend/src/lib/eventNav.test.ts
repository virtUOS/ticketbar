// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { EVENT_SECTIONS, eventHref, rememberTab, rememberedTab, sectionOf } from "./eventNav";

function fakeStorage() {
  const data = new Map<string, string>();
  return {
    getItem: (k: string) => data.get(k) ?? null,
    setItem: (k: string, v: string) => { data.set(k, v); },
    data,
  };
}
const broken = {
  getItem: () => { throw new Error("denied"); },
  setItem: () => { throw new Error("denied"); },
};

describe("sectionOf", () => {
  it.each([
    ["", "setup"], ["kontingente", "setup"], ["mitteilungen/3", "inform"],
    ["teilnehmende/12", "run"], ["quatsch", "setup"],
  ] as const)("%j → %s", (sub, section) => {
    expect(sectionOf(sub)).toBe(section);
  });
});

describe("EVENT_SECTIONS", () => {
  it("has the sections and tabs in the specified order", () => {
    expect(EVENT_SECTIONS.map((s) => [s.key, s.label, s.tabs.map((x) => x.path)])).toEqual([
      ["setup", "Set up", ["", "kontingente", "fragen", "team", "einstellungen"]],
      ["inform", "Inform", ["seiten", "mitteilungen"]],
      ["run", "Run", ["teilnehmende", "beitraege", "programm"]],
    ]);
  });
  it("lists each of the ten paths exactly once", () => {
    const paths = EVENT_SECTIONS.flatMap((s) => s.tabs.map((x) => x.path));
    expect(paths).toHaveLength(10);
    expect(new Set(paths).size).toBe(10);
  });
});

describe("remembered tab", () => {
  it("round-trips per event", () => {
    const s = fakeStorage();
    rememberTab(7, "programm", s);
    expect(rememberedTab(7, s)).toBe("programm");
    expect(rememberedTab(8, s)).toBeNull();
    expect(s.data.get("ticketbar:event-tab:7")).toBe("programm");
  });
  it("remembers the overview (empty path)", () => {
    const s = fakeStorage();
    rememberTab(7, "team", s);
    rememberTab(7, "", s);
    expect(rememberedTab(7, s)).toBe("");
  });
  it("ignores unknown paths when writing and reading", () => {
    const s = fakeStorage();
    rememberTab(7, "quatsch", s);
    expect(rememberedTab(7, s)).toBeNull();
    s.setItem("ticketbar:event-tab:7", "quatsch");
    expect(rememberedTab(7, s)).toBeNull();
  });
  it("survives a failing storage", () => {
    expect(() => rememberTab(7, "team", broken)).not.toThrow();
    expect(rememberedTab(7, broken)).toBeNull();
    expect(eventHref(7, broken)).toBe("/veranstaltungen/7");
  });
});

describe("eventHref", () => {
  it("is the bare event until a tab is remembered", () => {
    const s = fakeStorage();
    expect(eventHref(7, s)).toBe("/veranstaltungen/7");
    rememberTab(7, "programm", s);
    expect(eventHref(7, s)).toBe("/veranstaltungen/7/programm");
    rememberTab(7, "", s);
    expect(eventHref(7, s)).toBe("/veranstaltungen/7");
  });
});
