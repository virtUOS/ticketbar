// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Venue } from "../api/types";
import { venueFacts } from "./venues";

const base: Venue = {
  id: 1, organizer: "hoi", name_de: "Hörsaal", name_en: "Lecture hall",
  directions_de: "", directions_en: "", accessibility_de: "", accessibility_en: "",
  street: "", postal_code: "", city: "", room: "", map_url: "", is_active: true,
};

describe("venueFacts", () => {
  it("lists only filled-in details, in order", () => {
    const v = { ...base, room: "15/E04", street: "Neuer Graben 29", postal_code: "49074",
                city: "Osnabrück", map_url: "https://example.org/map",
                directions_de: "Eingang Ost", accessibility_en: "Step-free" };
    expect(venueFacts(v, "de")).toEqual([
      { label: "Room", value: "15/E04" },
      { label: "Address", value: "Neuer Graben 29, 49074 Osnabrück" },
      { label: "Map link", value: "https://example.org/map", link: true },
      { label: "Directions", value: "Eingang Ost" },
      { label: "Accessibility", value: "Step-free" },
    ]);
  });

  it("joins partial addresses without stray separators", () => {
    expect(venueFacts({ ...base, city: "Osnabrück" }, "de"))
      .toEqual([{ label: "Address", value: "Osnabrück" }]);
    expect(venueFacts({ ...base, street: "Neuer Graben 29" }, "de"))
      .toEqual([{ label: "Address", value: "Neuer Graben 29" }]);
  });

  it("prefers the UI language for texts", () => {
    const v = { ...base, directions_de: "Links", directions_en: "Left" };
    expect(venueFacts(v, "en")[0].value).toBe("Left");
  });

  it("is empty for a venue with a name only", () => {
    expect(venueFacts(base, "de")).toEqual([]);
  });
});
