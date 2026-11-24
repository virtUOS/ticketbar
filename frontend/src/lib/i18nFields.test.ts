// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { localized } from "./i18nFields";

describe("localized", () => {
  it("returns the value in the UI language", () => {
    expect(localized("Tag", "Day", "de")).toBe("Tag");
    expect(localized("Tag", "Day", "de-DE")).toBe("Tag");
    expect(localized("Tag", "Day", "en")).toBe("Day");
    expect(localized("Tag", "Day", "en-GB")).toBe("Day");
  });

  it("falls back to the other language when empty or missing", () => {
    expect(localized("", "Day", "de")).toBe("Day");
    expect(localized(null, "Day", "de")).toBe("Day");
    expect(localized("Tag", "", "en")).toBe("Tag");
    expect(localized("Tag", undefined, "en")).toBe("Tag");
    expect(localized(null, null, "de")).toBe("");
  });
});
