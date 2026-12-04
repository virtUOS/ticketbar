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
});
