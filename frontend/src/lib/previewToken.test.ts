// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { previewTokenStale } from "./previewToken";

const MIN = 60 * 1000;

describe("previewTokenStale", () => {
  it("keeps a fresh token", () => {
    expect(previewTokenStale(0, 0)).toBe(false);
    expect(previewTokenStale(0, 49 * MIN)).toBe(false);
  });
  it("renews from 50 minutes on", () => {
    expect(previewTokenStale(0, 50 * MIN)).toBe(true);
    expect(previewTokenStale(0, 59 * MIN)).toBe(true);
  });
});
