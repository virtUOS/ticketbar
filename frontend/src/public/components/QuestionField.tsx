// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import type { ReactNode } from "react";
import { useT } from "../layout";
import { optionLabel, type AnswerValue, type Question } from "../lib/form";

export const INPUT =
  "mt-1 block w-full rounded-md border border-slate-400 bg-white px-3 py-2 text-slate-900 dark:border-slate-500 dark:bg-slate-900 dark:text-slate-100";

export function RequiredMark() {
  const t = useT();
  return (
    <>
      <span aria-hidden="true"> *</span>
      <span className="sr-only"> ({t("required")})</span>
    </>
  );
}

export function FieldError({ id, message }: { id: string; message?: string }) {
  return message ? (
    <p id={id} className="mt-1 text-sm font-medium text-red-700 dark:text-red-300">
      {message}
    </p>
  ) : null;
}

function Hint({ id, text }: { id: string; text?: string }) {
  return text ? (
    <p id={id} className="mt-1 text-sm text-slate-600 dark:text-slate-300">
      {text}
    </p>
  ) : null;
}

/** Labelled group (radio/checkbox) with the error tied via aria-describedby. */
function Group({
  id,
  legend,
  required,
  hint,
  error,
  children,
}: {
  id: string;
  legend: string;
  required: boolean;
  hint?: string;
  error?: string;
  children: ReactNode;
}) {
  const describedBy = [hint ? `${id}-hint` : "", error ? `${id}-err` : ""].filter(Boolean).join(" ");
  return (
    <fieldset id={id} aria-describedby={describedBy || undefined} className="mt-4">
      <legend className="font-medium">
        {legend}
        {required && <RequiredMark />}
      </legend>
      <Hint id={`${id}-hint`} text={hint} />
      <div className="mt-1 space-y-1">{children}</div>
      <FieldError id={`${id}-err`} message={error} />
    </fieldset>
  );
}

const choiceCls = "flex items-center gap-2";

export function QuestionField({
  question,
  value,
  error,
  onChange,
}: {
  question: Question;
  value: AnswerValue;
  error?: string;
  onChange: (value: AnswerValue) => void;
}) {
  const t = useT();
  const id = `q-${question.id}`;
  const name = id;

  if (question.kind === "text") {
    return (
      <div className="mt-4">
        <label htmlFor={id} className="font-medium">
          {question.label}
          {question.required && <RequiredMark />}
        </label>
        <Hint id={`${id}-hint`} text={question.hint} />
        <textarea
          id={id}
          rows={3}
          value={typeof value === "string" ? value : ""}
          onChange={(e) => onChange(e.target.value)}
          aria-invalid={error ? true : undefined}
          aria-describedby={[question.hint ? `${id}-hint` : "", error ? `${id}-err` : ""].filter(Boolean).join(" ") || undefined}
          className={INPUT}
        />
        <FieldError id={`${id}-err`} message={error} />
      </div>
    );
  }

  if (question.kind === "choice") {
    return (
      <Group id={id} legend={question.label} required={question.required} hint={question.hint} error={error}>
        {question.options.map((option) => (
          <label key={option} className={choiceCls}>
            <input type="radio" name={name} value={option} checked={value === option} onChange={() => onChange(option)} />
            {optionLabel(question, option)}
          </label>
        ))}
      </Group>
    );
  }

  if (question.kind === "multi") {
    const selected = Array.isArray(value) ? value : [];
    return (
      <Group id={id} legend={question.label} required={question.required} hint={question.hint} error={error}>
        {question.options.map((option) => (
          <label key={option} className={choiceCls}>
            <input
              type="checkbox"
              value={option}
              checked={selected.includes(option)}
              onChange={(e) =>
                onChange(e.target.checked ? [...selected, option] : selected.filter((o) => o !== option))
              }
            />
            {optionLabel(question, option)}
          </label>
        ))}
      </Group>
    );
  }

  return (
    <Group id={id} legend={question.label} required={question.required} hint={question.hint} error={error}>
      <label className={choiceCls}>
        <input type="radio" name={name} checked={value === true} onChange={() => onChange(true)} />
        {t("Yes")}
      </label>
      <label className={choiceCls}>
        <input type="radio" name={name} checked={value === false} onChange={() => onChange(false)} />
        {t("No")}
      </label>
    </Group>
  );
}
