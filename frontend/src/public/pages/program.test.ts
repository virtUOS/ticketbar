// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { matchRoutes } from "react-router-dom";
import { routes } from "../router";
import { InfoRoute } from "./InfoPage";
import { ProgramRoute } from "./ProgramPage";

const leaf = (path: string) => {
  const matches = matchRoutes(routes, path) ?? [];
  const el = matches[matches.length - 1]?.route.element as { type?: unknown } | undefined;
  return el?.type;
};

describe("program route", () => {
  it("/e/<slug>/program goes to the program, not to an info page", () => {
    expect(leaf("/e/x/program")).toBe(ProgramRoute);
  });

  it("other sub-paths still go to info pages", () => {
    expect(leaf("/e/x/anfahrt")).toBe(InfoRoute);
  });
});
