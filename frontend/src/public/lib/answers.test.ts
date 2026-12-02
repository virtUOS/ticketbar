// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { describe, expect, it } from "vitest";
import type { Question } from "./form";
import { answerLabel, initialDraft, initialDrafts, isEmptyAnswer, joinOther, preselect, questionIntent, resetSavedDraft, splitOther, submitValue } from "./answers";

const q = (over: Partial<Question>): Question => ({
  id: 12,
  label: "Q",
  kind: "choice",
  options: ["Ja", "Nein", "Vielleicht"],
  option_labels: ["Yes", "No", "Maybe"],
  hint: "",
  required: false,
  allow_other: false,
  ...over,
});

describe("preselect", () => {
  it("picks the option at the index for choice", () => {
    expect(preselect(q({}), "1")).toBe("Nein");
  });
  it("ignores invalid indexes", () => {
    expect(preselect(q({}), "9")).toBeNull();
    expect(preselect(q({}), "-1")).toBeNull();
    expect(preselect(q({}), "x")).toBeNull();
    expect(preselect(q({}), null)).toBeNull();
  });
  it("maps bool 1/0", () => {
    expect(preselect(q({ kind: "bool", options: [] }), "1")).toBe(true);
    expect(preselect(q({ kind: "bool", options: [] }), "0")).toBe(false);
    expect(preselect(q({ kind: "bool", options: [] }), "2")).toBeNull();
  });
  it("does not preselect multi or text", () => {
    expect(preselect(q({ kind: "multi" }), "0")).toBeNull();
    expect(preselect(q({ kind: "text", options: [] }), "0")).toBeNull();
  });
});

describe("questionIntent", () => {
  it("reads q and a", () => {
    expect(questionIntent("?q=12&a=1")).toEqual({ questionId: 12, a: "1" });
    expect(questionIntent("q=12")).toEqual({ questionId: 12, a: null });
  });
  it("rejects a non-numeric or missing q", () => {
    expect(questionIntent("?q=x")).toBeNull();
    expect(questionIntent("?a=1")).toBeNull();
    expect(questionIntent("")).toBeNull();
  });
});

describe("splitOther / joinOther", () => {
  it("recognises free text for choice", () => {
    expect(splitOther(q({ allow_other: true }), "Nein")).toEqual({ selected: "Nein", other: "" });
    expect(splitOther(q({ allow_other: true }), "Dienstag")).toEqual({ selected: "", other: "Dienstag" });
  });
  it("recognises free text for multi", () => {
    expect(splitOther(q({ kind: "multi", allow_other: true }), ["Ja", "Dienstag"])).toEqual({
      selected: ["Ja"],
      other: "Dienstag",
    });
    expect(splitOther(q({ kind: "multi", allow_other: true }), ["Ja"])).toEqual({ selected: ["Ja"], other: "" });
  });
  it("treats everything as an option when other is not allowed", () => {
    expect(splitOther(q({}), "Dienstag")).toEqual({ selected: "Dienstag", other: "" });
  });
  it("joins back", () => {
    expect(joinOther(q({ allow_other: true }), "", " Dienstag ")).toBe("Dienstag");
    expect(joinOther(q({ allow_other: true }), "Ja", "")).toBe("Ja");
    expect(joinOther(q({ kind: "multi", allow_other: true }), ["Ja"], "Dienstag")).toEqual(["Ja", "Dienstag"]);
    expect(joinOther(q({ kind: "multi", allow_other: true }), ["Ja"], "  ")).toEqual(["Ja"]);
  });
});

describe("isEmptyAnswer", () => {
  it("is true for blank values", () => {
    expect(isEmptyAnswer("  ")).toBe(true);
    expect(isEmptyAnswer([])).toBe(true);
    expect(isEmptyAnswer(null)).toBe(true);
  });
  it("is false for answers, including false", () => {
    expect(isEmptyAnswer("x")).toBe(false);
    expect(isEmptyAnswer(["x"])).toBe(false);
    expect(isEmptyAnswer(false)).toBe(false);
  });
});

describe("initialDraft / submitValue", () => {
  it("starts empty per kind", () => {
    expect(initialDraft(q({}), null)).toBe("");
    expect(initialDraft(q({ kind: "multi" }), null)).toEqual([]);
    expect(initialDraft(q({ kind: "bool", options: [] }), null)).toBeNull();
  });
  it("uses the saved answer, else the preselection", () => {
    expect(initialDraft(q({ answer: "Ja" }), "1")).toBe("Ja");
    expect(initialDraft(q({}), "1")).toBe("Nein");
  });
  it("trims text and returns null for empty drafts", () => {
    expect(submitValue(q({ kind: "text", options: [] }), "  hi ")).toBe("hi");
    expect(submitValue(q({}), "")).toBeNull();
    expect(submitValue(q({ kind: "bool", options: [] }), false)).toBe(false);
  });
});

describe("resetSavedDraft", () => {
  it("resets only the saved question", () => {
    const saved = q({ id: 1, answer: "Ja" });
    const next = resetSavedDraft({ 1: "Nein", 2: "typed" }, saved);
    expect(next).toEqual({ 1: "Ja", 2: "typed" });
  });
  it("keeps drafts when the question is gone", () => {
    const drafts = { 2: "x" };
    expect(resetSavedDraft(drafts, undefined)).toBe(drafts);
  });
});

describe("answerLabel", () => {
  it("shows option labels and other text as is", () => {
    expect(answerLabel(q({}), "Ja", "Yes", "No")).toBe("Yes");
    expect(answerLabel(q({}), "Dienstag", "Yes", "No")).toBe("Dienstag");
    expect(answerLabel(q({ kind: "multi" }), ["Ja", "Vielleicht", "Dienstag"], "Yes", "No")).toBe("Yes, Maybe, Dienstag");
    expect(answerLabel(q({ kind: "bool", options: [] }), false, "Yes", "No")).toBe("No");
  });
});

describe("initialDrafts", () => {
  const a = q({ id: 1 });
  const b = q({ id: 2 });
  it("preselects only the question the mail link points at", () => {
    expect(initialDrafts([a, b], { questionId: 2, a: "1" })).toEqual({ 1: "", 2: "Nein" });
  });
  it("preselects nothing without intent or answer index", () => {
    expect(initialDrafts([a, b], null)).toEqual({ 1: "", 2: "" });
    expect(initialDrafts([a, b], { questionId: 1, a: null })).toEqual({ 1: "", 2: "" });
  });
  it("keeps saved answers", () => {
    expect(initialDrafts([q({ id: 1, answer: "Ja" })], { questionId: 1, a: "1" })).toEqual({ 1: "Ja" });
  });
});
