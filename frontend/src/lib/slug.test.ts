// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { slugify } from "./slug";

describe("slugify", () => {
  it.each([
    ["HOI", "hoi"],
    ["Zentrum für Lehre & Studium", "zentrum-fuer-lehre-studium"],
    ["  Größe Ärger Öl Übung  ", "groesse-aerger-oel-uebung"],
    ["Café-Team 2027", "cafe-team-2027"],
    ["--a__b--", "a-b"],
    ["", ""],
  ])("%s → %s", (name, slug) => {
    expect(slugify(name)).toBe(slug);
  });

  it("stays within Django's SlugField length", () => {
    expect(slugify("x".repeat(80))).toHaveLength(50);
    expect(slugify(`${"a".repeat(49)} b`)).toBe("a".repeat(49));
  });
});
