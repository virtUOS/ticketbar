// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { isPublicPath } from "./publicPath";

describe("isPublicPath", () => {
  it("serves the preview from the public bundle", () => {
    expect(isPublicPath("/vorschau/abc")).toBe(true);
    expect(isPublicPath("/vorschau/abc?lang=en")).toBe(true);
    expect(isPublicPath("/vorschau/")).toBe(false);
  });
  it("keeps the other public paths", () => {
    for (const p of ["/e/x", "/r/x/y", "/f/x", "/o/x", "/embed", "/embed?a=1", "/datenschutz", "/barrierefreiheit"]) {
      expect(isPublicPath(p)).toBe(true);
    }
  });
  it("leaves the admin SPA alone", () => {
    for (const p of ["/veranstaltungen/1", "/", "/vorschauen/x"]) expect(isPublicPath(p)).toBe(false);
  });
});
