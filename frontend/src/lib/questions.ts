// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Pure helpers of the question form (shared by event questions and question templates). */
import type { QuestionInput, QuestionKind } from "../api/types";

export interface OptionRow {
  de: string;
  en: string;
}

export interface QuestionFormValue {
  label_de: string;
  label_en: string;
  hint_de: string;
  hint_en: string;
  kind: QuestionKind;
  options: OptionRow[];
  required: boolean;
  in_form: boolean;
  allow_other: boolean;
}

export const hasOptions = (kind: QuestionKind) => kind === "choice" || kind === "multi";

/** Non-empty German rows; `options_en` stays empty unless at least one row has an English text
 *  (then it has one entry per kept row, so the lists stay parallel). */
export function optionsPayload(rows: OptionRow[]): { options: string[]; options_en: string[] } {
  const kept = rows
    .map((r) => ({ de: r.de.trim(), en: r.en.trim() }))
    .filter((r) => r.de !== "");
  const options = kept.map((r) => r.de);
  const anyEnglish = kept.some((r) => r.en !== "");
  return { options, options_en: anyEnglish ? kept.map((r) => r.en) : [] };
}

/** Some, but not all, options have an English text, or an English text sits next to an empty
 *  German row (it would be dropped silently). */
export function englishOptionsIncomplete(rows: OptionRow[]): boolean {
  const kept = rows.filter((r) => r.de.trim() !== "");
  const withEnglish = kept.filter((r) => r.en.trim() !== "").length;
  const orphanEnglish = rows.some((r) => r.de.trim() === "" && r.en.trim() !== "");
  return orphanEnglish || (withEnglish > 0 && withEnglish < kept.length);
}

/** Rows for the editor: at least two, English padded to the German length. */
export function optionRows(options: string[], optionsEn: string[]): OptionRow[] {
  const rows = options.map((de, i) => ({ de, en: optionsEn[i] ?? "" }));
  while (rows.length < 2) rows.push({ de: "", en: "" });
  return rows;
}

export function emptyQuestionForm(): QuestionFormValue {
  return { label_de: "", label_en: "", hint_de: "", hint_en: "", kind: "choice", options: optionRows([], []), required: false, in_form: true, allow_other: false };
}

type QuestionLike = {
  label_de: string; label_en: string; hint_de: string; hint_en: string; kind: QuestionKind;
  options: string[]; options_en: string[]; required: boolean;
  in_form?: boolean; allow_other?: boolean;
};

export function questionToForm(q: QuestionLike): QuestionFormValue {
  return {
    label_de: q.label_de, label_en: q.label_en, hint_de: q.hint_de ?? "", hint_en: q.hint_en ?? "",
    kind: q.kind, options: optionRows(q.options, q.options_en ?? []), required: q.required,
    in_form: q.in_form ?? true, allow_other: q.allow_other ?? false,
  };
}

export function formToInput(form: QuestionFormValue): Required<Pick<QuestionInput,
  "label_de" | "label_en" | "hint_de" | "hint_en" | "kind" | "options" | "options_en" | "required" | "in_form" | "allow_other">> {
  const payload = hasOptions(form.kind) ? optionsPayload(form.options) : { options: [], options_en: [] };
  return {
    label_de: form.label_de.trim(), label_en: form.label_en.trim(),
    hint_de: form.hint_de.trim(), hint_en: form.hint_en.trim(),
    kind: form.kind, required: form.required, in_form: form.in_form,
    allow_other: hasOptions(form.kind) && form.allow_other, ...payload,
  };
}

/** Fills each empty English option from its German text via `translate`, one
 *  after another (a machine-translation draft the person still saves); filled rows
 *  stay as they are. A failed option stays empty and is counted in `failed`. */
export async function fillEmptyEnglish(
  rows: OptionRow[],
  translate: (text: string, source: string, target: string) => Promise<string>,
): Promise<{ rows: OptionRow[]; failed: number }> {
  const out: OptionRow[] = [];
  let failed = 0;
  for (const r of rows) {
    const de = r.de.trim();
    if (!de || r.en.trim()) {
      out.push(r);
      continue;
    }
    try {
      out.push({ ...r, en: (await translate(de, "de", "en")).trim() });
    } catch {
      out.push(r);
      failed += 1;
    }
  }
  return { rows: out, failed };
}
