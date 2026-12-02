// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers for answering follow-up questions on "My registration" and for
 *  the free-text "Other" entry. Reading `?q=&a=` only preselects; saving is a
 *  separate POST started by the person. */
import { optionLabel, type Question } from "./form";

export type AnswerValue = string | string[] | boolean;
type Draft = AnswerValue | null;

/** Value a mail button stands for (`a` = option index, bool: 1 yes / 0 no); null if it does not fit. */
export function preselect(question: Question, a: string | null): AnswerValue | null {
  if (a === null) return null;
  if (question.kind === "bool") return a === "1" ? true : a === "0" ? false : null;
  if (question.kind === "choice" && /^\d+$/.test(a)) return question.options[Number(a)] ?? null;
  return null;
}

/** `?q=<question id>&a=<index>` from the follow-up mail. */
export function questionIntent(search: string): { questionId: number; a: string | null } | null {
  const params = new URLSearchParams(search);
  const q = params.get("q");
  if (q === null || !/^\d+$/.test(q)) return null;
  return { questionId: Number(q), a: params.get("a") };
}

/** Separates the free "Other" text from the listed options (at most one other entry). */
export function splitOther(
  question: Question,
  value: Draft | undefined,
): { selected: string | string[]; other: string } {
  if (question.kind === "multi") {
    const list = Array.isArray(value) ? value : [];
    if (!question.allow_other) return { selected: list, other: "" };
    return {
      selected: list.filter((v) => question.options.includes(v)),
      other: list.find((v) => !question.options.includes(v)) ?? "",
    };
  }
  const text = typeof value === "string" ? value : "";
  if (question.allow_other && text !== "" && !question.options.includes(text)) return { selected: "", other: text };
  return { selected: text, other: "" };
}

/** Inverse of `splitOther`; the other text is trimmed and left out when blank. */
export function joinOther(question: Question, selected: string | string[], other: string): AnswerValue {
  const text = other.trim();
  if (question.kind === "multi") {
    const list = Array.isArray(selected) ? selected : [];
    return text ? [...list, text] : list;
  }
  return text ? text : typeof selected === "string" ? selected : "";
}

export function isEmptyAnswer(value: Draft | undefined): boolean {
  if (value === null || value === undefined) return true;
  if (typeof value === "string") return value.trim() === "";
  if (Array.isArray(value)) return value.length === 0;
  return false; // a boolean is always an answer
}

/** Starting value of the form field: saved answer, else the mail preselection, else empty. */
export function initialDraft(question: Question, a: string | null): Draft {
  if (question.answer !== null && question.answer !== undefined) return question.answer;
  return preselect(question, a) ?? (question.kind === "multi" ? [] : question.kind === "bool" ? null : "");
}

/** Starting drafts of all questions; only the question the mail link points at gets its preselection. */
export function initialDrafts(
  questions: Question[],
  intent: { questionId: number; a: string | null } | null,
): Record<number, Draft> {
  return Object.fromEntries(
    questions.map((q) => [q.id, initialDraft(q, intent !== null && intent.questionId === q.id ? intent.a : null)]),
  );
}

/** What is sent to the server; null when there is nothing to send. */
export function submitValue(question: Question, draft: Draft): AnswerValue | null {
  if (isEmptyAnswer(draft)) return null;
  return question.kind === "text" && typeof draft === "string" ? draft.trim() : (draft as AnswerValue);
}

/** After a save: only the saved question's draft restarts from its new answer; other drafts stay. */
export function resetSavedDraft(
  drafts: Record<number, Draft>,
  saved: Question | undefined,
): Record<number, Draft> {
  return saved ? { ...drafts, [saved.id]: initialDraft(saved, null) } : drafts;
}

/** Answer as shown: options by their label in the active language, other text unchanged. */
export function answerLabel(question: Question, value: Draft | undefined, yes: string, no: string): string {
  if (typeof value === "boolean") return value ? yes : no;
  if (Array.isArray(value)) return value.map((v) => optionLabel(question, v)).join(", ");
  return typeof value === "string" ? optionLabel(question, value) : "";
}
