// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import { emptyQuestionForm, englishOptionsIncomplete, fillEmptyEnglish, formToInput, optionRows, optionsPayload, questionToForm } from "./questions";

describe("optionsPayload", () => {
  it("drops empty rows", () => {
    expect(optionsPayload([{ de: "A", en: "" }, { de: "  ", en: "" }, { de: "B", en: "" }]))
      .toEqual({ options: ["A", "B"], options_en: [] });
  });
  it("leaves options_en empty when only German is given", () => {
    expect(optionsPayload([{ de: "Ja", en: "" }, { de: "Nein", en: "" }]).options_en).toEqual([]);
  });
  it("keeps German and English parallel", () => {
    expect(optionsPayload([{ de: "Ja", en: "Yes" }, { de: "", en: "orphan" }, { de: "Nein", en: " No " }]))
      .toEqual({ options: ["Ja", "Nein"], options_en: ["Yes", "No"] });
  });
});

describe("englishOptionsIncomplete", () => {
  it("is false for none or all", () => {
    expect(englishOptionsIncomplete([{ de: "A", en: "" }, { de: "B", en: "" }])).toBe(false);
    expect(englishOptionsIncomplete([{ de: "A", en: "a" }, { de: "B", en: "b" }])).toBe(false);
  });
  it("is true for some", () => {
    expect(englishOptionsIncomplete([{ de: "A", en: "a" }, { de: "B", en: "" }])).toBe(true);
  });
  it("ignores empty rows", () => {
    expect(englishOptionsIncomplete([{ de: "A", en: "a" }, { de: "", en: "" }])).toBe(false);
  });
  it("flags English text next to an empty German row", () => {
    expect(englishOptionsIncomplete([{ de: "A", en: "a" }, { de: "B", en: "b" }, { de: "", en: "c" }])).toBe(true);
  });
});

describe("form conversion", () => {
  it("pads rows to two and aligns English", () => {
    expect(optionRows(["A"], [])).toEqual([{ de: "A", en: "" }, { de: "", en: "" }]);
    expect(optionRows(["A", "B"], ["a"])).toEqual([{ de: "A", en: "a" }, { de: "B", en: "" }]);
  });
  it("sends no options for kinds without options", () => {
    const form = questionToForm({
      label_de: "Frage", label_en: "", hint_de: "Hinweis", hint_en: "", kind: "choice",
      options: ["A", "B"], options_en: [], required: true,
    });
    expect(formToInput({ ...form, kind: "text" })).toMatchObject({ options: [], options_en: [], hint_de: "Hinweis" });
    expect(formToInput(form).options).toEqual(["A", "B"]);
  });
});

describe("fillEmptyEnglish", () => {
  const fake = async (text: string, source: string, target: string) => `${text}:${source}>${target}`;
  it("translates only rows with German text and no English", async () => {
    const rows = [{ de: "vegan", en: "" }, { de: "halal", en: "Halal" }, { de: "", en: "" }, { de: " koscher ", en: "  " }];
    expect(await fillEmptyEnglish(rows, fake)).toEqual({
      rows: [
        { de: "vegan", en: "vegan:de>en" },
        { de: "halal", en: "Halal" },
        { de: "", en: "" },
        { de: " koscher ", en: "koscher:de>en" },
      ],
      failed: 0,
    });
  });
  it("calls nothing when every row is translated", async () => {
    let calls = 0;
    const counting = async (text: string) => { calls += 1; return text; };
    await fillEmptyEnglish([{ de: "A", en: "a" }], counting);
    expect(calls).toBe(0);
  });
  it("keeps the successes when one option fails", async () => {
    const flaky = async (text: string) => {
      if (text === "B") throw new Error("down");
      return text.toLowerCase();
    };
    expect(await fillEmptyEnglish([{ de: "A", en: "" }, { de: "B", en: "" }, { de: "C", en: "" }], flaky)).toEqual({
      rows: [{ de: "A", en: "a" }, { de: "B", en: "" }, { de: "C", en: "c" }],
      failed: 1,
    });
  });
});

describe("in_form and allow_other", () => {
  const base = {
    label_de: "F", label_en: "", hint_de: "", hint_en: "", kind: "choice" as const,
    options: ["A", "B"], options_en: [], required: false, in_form: true, allow_other: true,
  };
  it("round-trips through the form", () => {
    const input = formToInput(questionToForm({ ...base, in_form: false }));
    expect(input).toMatchObject({ in_form: false, allow_other: true });
  });
  it("sends allow_other false for kinds that cannot have it", () => {
    expect(formToInput({ ...questionToForm(base), kind: "text" }).allow_other).toBe(false);
    expect(formToInput({ ...questionToForm(base), kind: "bool" }).allow_other).toBe(false);
    expect(formToInput({ ...questionToForm(base), kind: "multi" }).allow_other).toBe(true);
  });
  it("new questions are in the form without free text", () => {
    expect(emptyQuestionForm()).toMatchObject({ in_form: true, allow_other: false });
  });
});
