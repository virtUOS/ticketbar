// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Form fields of one question (label, type, options with English texts, required, hint).
 *  Shared by the event questions dialog and the question template dialog. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Languages, Plus, X } from "lucide-react";
import { TranslatableField, isTranslationEnabled } from "@basicbar/ui";
import type { QuestionKind } from "../api/types";
import { fieldError } from "../lib/errors";
import { englishOptionsIncomplete, fillEmptyEnglish, hasOptions, type OptionRow, type QuestionFormValue } from "../lib/questions";
import { translateContent } from "../translation";
import { Button, Field, Select, TextInput } from "./ui";

// t("Single choice") t("Multiple choice") t("Yes/No") t("Short text")
export const QUESTION_KINDS: Record<QuestionKind, string> = {
  choice: "Single choice",
  multi: "Multiple choice",
  bool: "Yes/No",
  text: "Short text",
};

/** Fields shown next to their inputs (pass to `<ErrorNote shownFields>`). */
export const QUESTION_FORM_FIELDS = [
  "label_de", "label_en", "hint_de", "hint_en", "kind", "options", "options_en", "required", "in_form", "allow_other",
];

const labelClass = "text-sm font-medium text-slate-700 dark:text-slate-300";
const errorClass = "mt-1 block text-xs text-red-700 dark:text-red-400";

export function QuestionFields({ value, onChange, fields, kindHint }: {
  value: QuestionFormValue;
  onChange: (value: QuestionFormValue) => void;
  /** `errorFields(error)` of the last failed save. */
  fields?: Record<string, string[]>;
  /** Extra hint below the type select. */
  kindHint?: string;
}) {
  const { t } = useTranslation();
  const set = (p: Partial<QuestionFormValue>) => onChange({ ...value, ...p });
  const labelError = [fieldError(fields, "label_de", t), fieldError(fields, "label_en", t)].filter(Boolean).join(" ");
  const hintError = [fieldError(fields, "hint_de", t), fieldError(fields, "hint_en", t)].filter(Boolean).join(" ");
  return (
    <>
      <div>
        <TranslatableField label={t("Question")} required labelClassName={labelClass}
                           hint={t("The German text is required.")}
                           values={{ de: value.label_de, en: value.label_en }}
                           onChange={(lang, text) => set({ [`label_${lang}`]: text } as Partial<QuestionFormValue>)} />
        {labelError && <span role="alert" className={errorClass}>{labelError}</span>}
      </div>
      <Field label={t("Type")} error={fieldError(fields, "kind", t)} hint={kindHint}>
        <Select value={value.kind} onChange={(e) => set({ kind: e.target.value as QuestionKind })}>
          {(Object.keys(QUESTION_KINDS) as QuestionKind[]).map((k) => (
            <option key={k} value={k}>{t(QUESTION_KINDS[k])}</option>
          ))}
        </Select>
      </Field>
      {hasOptions(value.kind) && (
        <OptionsInput rows={value.options} onChange={(options) => set({ options })}
                      error={[fieldError(fields, "options", t), fieldError(fields, "options_en", t)].filter(Boolean).join(" ")} />
      )}
      {hasOptions(value.kind) && (
        <div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={value.allow_other} onChange={(e) => set({ allow_other: e.target.checked })} />
            {t("Allow 'Other' with free text")}
          </label>
          {fieldError(fields, "allow_other", t) && (
            <span role="alert" className={errorClass}>{fieldError(fields, "allow_other", t)}</span>
          )}
        </div>
      )}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={value.required} onChange={(e) => set({ required: e.target.checked })} />
        {t("Required")}
      </label>
      <div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={value.in_form} onChange={(e) => set({ in_form: e.target.checked })} />
          {t("Show in registration form")}
        </label>
        {!value.in_form && (
          <span className="mt-1 block text-xs text-slate-500">
            {t("Not asked at registration. You can send it later as a follow-up question.")}
          </span>
        )}
        {fieldError(fields, "in_form", t) && (
          <span role="alert" className={errorClass}>{fieldError(fields, "in_form", t)}</span>
        )}
      </div>
      <div>
        <TranslatableField label={t("Hint")} multiline rows={2} labelClassName={labelClass}
                           hint={t("Shown below the question in the registration form, e.g. why you ask and when the answer is deleted.")}
                           values={{ de: value.hint_de, en: value.hint_en }}
                           onChange={(lang, text) => set({ [`hint_${lang}`]: text } as Partial<QuestionFormValue>)} />
        {hintError && <span role="alert" className={errorClass}>{hintError}</span>}
      </div>
    </>
  );
}

/** One row per option: German text and, next to it, the optional English text; at least two rows. */
function OptionsInput({ rows, onChange, error }: {
  rows: OptionRow[]; onChange: (rows: OptionRow[]) => void; error?: string;
}) {
  const { t } = useTranslation();
  const [translating, setTranslating] = useState(false);
  const [translateFailed, setTranslateFailed] = useState(false);
  const update = (i: number, p: Partial<OptionRow>) => onChange(rows.map((r, j) => (j === i ? { ...r, ...p } : r)));
  const canSuggest = isTranslationEnabled() && rows.some((r) => r.de.trim() && !r.en.trim());

  async function suggest() {
    setTranslating(true);
    setTranslateFailed(false);
    try {
      const result = await fillEmptyEnglish(rows, (text, source, target) => translateContent(text, source, target, "text"));
      onChange(result.rows);
      setTranslateFailed(result.failed > 0);
    } finally {
      setTranslating(false);
    }
  }

  return (
    <fieldset>
      <legend className={`mb-1 ${labelClass}`}>{t("Options")}</legend>
      <ul className="space-y-2">
        {rows.map((r, i) => (
          <li key={i} className="flex items-center gap-2">
            <TextInput aria-label={t("Option {{n}}", { n: i + 1 })} value={r.de} maxLength={200} disabled={translating}
                       onChange={(e) => update(i, { de: e.target.value })} />
            <TextInput aria-label={t("Option {{n}} (English)", { n: i + 1 })} placeholder={t("English")}
                       disabled={translating} value={r.en} maxLength={200} onChange={(e) => update(i, { en: e.target.value })} />
            <button type="button" disabled={translating || rows.length <= 2} title={t("Remove option")} aria-label={t("Remove option")}
                    onClick={() => onChange(rows.filter((_, j) => j !== i))}
                    className="rounded-md p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-30 dark:hover:bg-red-950/40">
              <X aria-hidden className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button disabled={translating} onClick={() => onChange([...rows, { de: "", en: "" }])}>
          <span className="inline-flex items-center gap-1"><Plus aria-hidden className="h-4 w-4" />{t("Add option")}</span>
        </Button>
        {canSuggest && (
          <Button onClick={() => void suggest()} disabled={translating}>
            <span className="inline-flex items-center gap-1">
              <Languages aria-hidden className="h-4 w-4" />
              {translating ? t("Translating…") : t("Suggest English options")}
            </span>
          </Button>
        )}
      </div>
      {translateFailed && (
        <span role="alert" className={errorClass}>{t("Some options could not be translated. Please try again later.")}</span>
      )}
      <span className="mt-1 block text-xs text-slate-500">{t("At least two options.")}</span>
      {englishOptionsIncomplete(rows) && (
        <span role="status" className="mt-1 block text-xs text-amber-800 dark:text-amber-300">
          {t("Please translate all options or none.")}
        </span>
      )}
      {error && <span role="alert" className={errorClass}>{error}</span>}
    </fieldset>
  );
}
