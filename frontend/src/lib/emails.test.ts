// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { parseEmails } from "./emails";

describe("parseEmails", () => {
  it("is empty for blank input", () => {
    expect(parseEmails("")).toEqual({ emails: [], invalid: [] });
    expect(parseEmails("  \n\n ,; ")).toEqual({ emails: [], invalid: [] });
  });

  it("splits on newlines, commas, semicolons and whitespace", () => {
    const text = "a@uos.de\nb@uos.de, c@uos.de;d@uos.de e@uos.de\t f@uos.de\r\ng@uos.de";
    expect(parseEmails(text).emails).toEqual([
      "a@uos.de", "b@uos.de", "c@uos.de", "d@uos.de", "e@uos.de", "f@uos.de", "g@uos.de",
    ]);
  });

  it("trims, lower-cases and removes duplicates in order", () => {
    expect(parseEmails("  Ada@UOS.de \nada@uos.de\nBob@uos.de\nada@uos.DE").emails)
      .toEqual(["ada@uos.de", "bob@uos.de"]);
  });

  it("reports invalid entries once each and keeps them out of the list", () => {
    const result = parseEmails("ada@uos.de\nnot-an-address\nbob@\n@uos.de\nnot-an-address\nx@y");
    expect(result.emails).toEqual(["ada@uos.de"]);
    expect(result.invalid).toEqual(["not-an-address", "bob@", "@uos.de", "x@y"]);
  });

  it("rejects addresses with two @", () => {
    expect(parseEmails("a@b@uos.de").invalid).toEqual(["a@b@uos.de"]);
  });
});
