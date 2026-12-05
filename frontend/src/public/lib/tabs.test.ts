// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { eventTabs } from "./tabs";

const pages = [
  { slug: "anreise", title: "Anreise" },
  { slug: "programm-hinweise", title: "Hinweise" },
];

describe("eventTabs", () => {
  it("has no tabs without pages", () => {
    expect(eventTabs([], "tag")).toEqual([]);
    expect(eventTabs([], "tag", new URLSearchParams("event=tag&lang=de"))).toEqual([]);
  });

  it("starts with the overview, then one tab per page in order", () => {
    expect(eventTabs(pages, "tag")).toEqual([
      { key: "", label: null, href: "/e/tag" },
      { key: "anreise", label: "Anreise", href: "/e/tag/anreise" },
      { key: "programm-hinweise", label: "Hinweise", href: "/e/tag/programm-hinweise" },
    ]);
  });

  it("appends the language to standalone links and encodes the slugs", () => {
    const tabs = eventTabs([{ slug: "a b", title: "A" }], "t&x", undefined, "en");
    expect(tabs.map((t) => t.href)).toEqual(["/e/t%26x?lang=en", "/e/t%26x/a%20b?lang=en"]);
  });

  it("points to /embed in the frame and keeps organizer and lang", () => {
    const tabs = eventTabs(pages, "tag", new URLSearchParams("event=tag&page=anreise&organizer=hoi&lang=en"));
    expect(tabs.map((t) => t.href)).toEqual([
      "/embed?event=tag&organizer=hoi&lang=en",
      "/embed?event=tag&page=anreise&organizer=hoi&lang=en",
      "/embed?event=tag&page=programm-hinweise&organizer=hoi&lang=en",
    ]);
  });

  it("adds the program tab after the overview, even without pages", () => {
    const tabs = eventTabs([], "x", undefined, "de", true);
    expect(tabs.map((t) => t.key)).toEqual(["", "program"]);
    expect(tabs[1]).toEqual({ key: "program", label: null, href: "/e/x/program?lang=de" });
  });

  it("orders overview, program, then pages", () => {
    expect(eventTabs(pages, "tag", undefined, undefined, true).map((t) => t.href)).toEqual([
      "/e/tag",
      "/e/tag/program",
      "/e/tag/anreise",
      "/e/tag/programm-hinweise",
    ]);
  });

  it("drops view when leaving the program in the frame", () => {
    const tabs = eventTabs(
      [{ slug: "anfahrt", title: "Anfahrt" }],
      "x",
      new URLSearchParams("event=x&view=program&organizer=o&lang=de"),
      undefined,
      true,
    );
    expect(tabs.map((t) => t.href)).toEqual([
      "/embed?event=x&organizer=o&lang=de",
      "/embed?event=x&view=program&organizer=o&lang=de",
      "/embed?event=x&page=anfahrt&organizer=o&lang=de",
    ]);
  });

  it("drops page when going from a page to the program in the frame", () => {
    const tabs = eventTabs(
      [{ slug: "anfahrt", title: "Anfahrt" }],
      "x",
      new URLSearchParams("event=x&page=anfahrt&lang=de"),
      undefined,
      true,
    );
    expect(tabs[1].href).toBe("/embed?event=x&view=program&lang=de");
  });
});
