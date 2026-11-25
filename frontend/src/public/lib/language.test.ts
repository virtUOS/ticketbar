// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { detectLanguage, withLanguage } from "./language";

describe("detectLanguage", () => {
  it("prefers ?lang=", () => {
    expect(detectLanguage("?lang=en", ["de-DE"])).toBe("en");
    expect(detectLanguage("?lang=DE", ["en-US"])).toBe("de");
  });
  it("falls back to the browser languages, first supported wins", () => {
    expect(detectLanguage("", ["fr-FR", "en-GB", "de"])).toBe("en");
  });
  it("ignores unsupported ?lang= and defaults to de", () => {
    expect(detectLanguage("?lang=fr", ["fr"])).toBe("de");
    expect(detectLanguage("", [])).toBe("de");
  });
});

describe("withLanguage", () => {
  it("sets lang and keeps other parameters", () => {
    expect(withLanguage("?x=1&lang=de", "en")).toBe("?x=1&lang=en");
    expect(withLanguage("", "de")).toBe("?lang=de");
  });
});
