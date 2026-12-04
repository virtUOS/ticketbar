// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useId, useRef, useState } from "react";
import { PublicError } from "../api";
import { useT } from "../layout";
import {
  ABSTRACT_MAX,
  AFFILIATION_MAX,
  MAX_CONTRIBUTORS,
  NAME_MAX,
  TITLE_MAX,
  draftErrors,
  fieldErrorText,
  serverFieldErrors,
  toPayload,
  type ContributionDraft,
  type Submissions,
} from "../lib/contribution";
import { publicErrorText } from "../lib/errors";
import { createSubmitGuard } from "../lib/submitGuard";
import { FieldError, INPUT, RequiredMark } from "./QuestionField";

const primary = "rounded-md bg-brand-600 px-5 py-2.5 font-semibold text-white hover:bg-brand-700 disabled:opacity-60";
const secondary =
  "rounded-md border border-slate-400 px-5 py-2.5 font-semibold hover:bg-slate-100 disabled:opacity-60 dark:border-slate-500 dark:hover:bg-slate-800";
const link = "text-brand-700 underline dark:text-brand-300";

/** Form for a new or an edited contribution. `onSave` rejects with a PublicError. */
export function ContributionForm({
  initial,
  submissions,
  editing,
  onSave,
  onCancel,
  onStale,
}: {
  initial: ContributionDraft;
  submissions: Submissions;
  editing: boolean;
  onSave: (body: ReturnType<typeof toPayload>) => Promise<void>;
  onCancel: () => void;
  /** The server said the situation changed (window closed, limit reached …): reload. */
  onStale: () => void;
}) {
  const t = useT();
  const uid = useId();
  const [draft, setDraft] = useState(initial);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const guard = useRef(createSubmitGuard());
  const errorRef = useRef<HTMLParagraphElement>(null);
  const set = (patch: Partial<ContributionDraft>) => setDraft((d) => ({ ...d, ...patch }));
  const id = (name: string) => `${uid}-${name}`;
  const err = (key: string) => (errors[key] ? fieldErrorText(errors[key], t) : undefined);
  const describe = (key: string, hint?: boolean) =>
    [hint ? id(`${key}-hint`) : "", errors[key] ? id(`${key}-err`) : ""].filter(Boolean).join(" ") || undefined;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const local = draftErrors(draft);
    setFormError(null);
    setErrors(local);
    if (Object.keys(local).length > 0) {
      setFormError(t("Please check your entries."));
      setTimeout(() => errorRef.current?.focus(), 0);
      return;
    }
    const result = await guard.current.run(async () => {
      setBusy(true);
      try {
        await onSave(toPayload(draft));
      } catch (error) {
        const code = error instanceof PublicError ? error.code : "network";
        const fields = error instanceof PublicError ? serverFieldErrors(error.fields) : {};
        setErrors(fields);
        setFormError(publicErrorText(code, t, error instanceof PublicError ? error.retryAfter : undefined));
        if (["submissions_closed", "not_eligible", "submission_limit", "not_editable"].includes(code)) onStale();
        setTimeout(() => errorRef.current?.focus(), 0);
      } finally {
        setBusy(false);
      }
    });
    void result;
  }

  const rowErr = (i: number) => {
    const code = errors[`contributor-${i}`];
    return code ? fieldErrorText(code, t) : undefined;
  };

  return (
    <form onSubmit={submit} noValidate className="mt-4 rounded-md border border-slate-400 p-4 dark:border-slate-500">
      <h3 className="text-lg font-semibold">{editing ? t("Edit contribution") : t("Submit a contribution")}</h3>
      {formError && (
        <p ref={errorRef} tabIndex={-1} role="alert" className="mt-3 rounded-md border border-red-700 bg-red-50 p-3 text-red-900 dark:border-red-400 dark:bg-red-950 dark:text-red-100">
          {formError}
        </p>
      )}

      <div className="mt-4">
        <label htmlFor={id("title")} className="font-medium">
          {t("Title")}
          <RequiredMark />
        </label>
        <input
          id={id("title")}
          type="text"
          value={draft.title}
          maxLength={TITLE_MAX}
          onChange={(e) => set({ title: e.target.value })}
          aria-invalid={errors.title ? true : undefined}
          aria-describedby={describe("title")}
          className={INPUT}
        />
        <FieldError id={id("title-err")} message={err("title")} />
      </div>

      <div className="mt-4">
        <label htmlFor={id("abstract")} className="font-medium">{t("Abstract")}</label>
        <textarea
          id={id("abstract")}
          rows={6}
          value={draft.abstract}
          maxLength={ABSTRACT_MAX}
          onChange={(e) => set({ abstract: e.target.value })}
          aria-invalid={errors.abstract ? true : undefined}
          aria-describedby={describe("abstract", true)}
          className={INPUT}
        />
        <p id={id("abstract-hint")} className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          {t("Plain text.")} {draft.abstract.length} / {ABSTRACT_MAX}
        </p>
        <FieldError id={id("abstract-err")} message={err("abstract")} />
      </div>

      <fieldset className="mt-4" aria-describedby={describe("duration_minutes")}>
        <legend className="font-medium">
          {t("Duration")}
          <RequiredMark />
        </legend>
        <div className="mt-1 space-y-1">
          {submissions.durations.map((m) => (
            <label key={m} className="flex items-center gap-2">
              <input type="radio" name={id("duration")} checked={draft.duration === m} onChange={() => set({ duration: m })} />
              {t("{{n}} minutes", { n: m })}
            </label>
          ))}
        </div>
        <FieldError id={id("duration_minutes-err")} message={err("duration_minutes")} />
      </fieldset>

      {submissions.tracks.length > 0 && (
        <div className="mt-4">
          <label htmlFor={id("track")} className="font-medium">{t("Track")}</label>
          <select
            id={id("track")}
            value={draft.track ?? ""}
            onChange={(e) => set({ track: e.target.value ? Number(e.target.value) : null })}
            aria-invalid={errors.track ? true : undefined}
            aria-describedby={describe("track")}
            className={INPUT}
          >
            <option value="">{t("No track")}</option>
            {submissions.tracks.map((tr) => (
              <option key={tr.id} value={tr.id}>{tr.name}</option>
            ))}
          </select>
          <FieldError id={id("track-err")} message={err("track")} />
        </div>
      )}

      <div className="mt-4">
        <label htmlFor={id("affiliation")} className="font-medium">{t("Your affiliation")}</label>
        <input
          id={id("affiliation")}
          type="text"
          value={draft.affiliation}
          maxLength={AFFILIATION_MAX}
          onChange={(e) => set({ affiliation: e.target.value })}
          aria-invalid={errors.affiliation ? true : undefined}
          aria-describedby={describe("affiliation")}
          className={INPUT}
        />
        <FieldError id={id("affiliation-err")} message={err("affiliation")} />
      </div>

      <fieldset className="mt-4" aria-describedby={describe("contributors")}>
        <legend className="font-medium">{t("Further contributors")}</legend>
        <FieldError id={id("contributors-err")} message={err("contributors")} />
        {draft.contributors.map((p, i) => {
          const rowId = id(`person-${i}`);
          const message = rowErr(i);
          return (
            <div key={i} role="group" aria-label={t("Further person {{n}}", { n: i + 1 })} className="mt-3 rounded-md border border-slate-300 p-3 dark:border-slate-600">
              <label htmlFor={`${rowId}-name`} className="font-medium">
                {t("Name")}
                <RequiredMark />
              </label>
              <input
                id={`${rowId}-name`}
                type="text"
                value={p.name}
                maxLength={NAME_MAX}
                onChange={(e) =>
                  set({ contributors: draft.contributors.map((q, j) => (j === i ? { ...q, name: e.target.value } : q)) })
                }
                aria-invalid={message ? true : undefined}
                aria-describedby={message ? `${rowId}-err` : undefined}
                className={INPUT}
              />
              <FieldError id={`${rowId}-err`} message={message} />
              <label htmlFor={`${rowId}-aff`} className="mt-3 block font-medium">{t("Affiliation")}</label>
              <input
                id={`${rowId}-aff`}
                type="text"
                value={p.affiliation}
                maxLength={AFFILIATION_MAX}
                onChange={(e) =>
                  set({ contributors: draft.contributors.map((q, j) => (j === i ? { ...q, affiliation: e.target.value } : q)) })
                }
                className={INPUT}
              />
              <button
                type="button"
                onClick={() => set({ contributors: draft.contributors.filter((_, j) => j !== i) })}
                className={`mt-2 ${link}`}
              >
                {t("Remove")}
                <span className="sr-only"> ({t("Further person {{n}}", { n: i + 1 })})</span>
              </button>
            </div>
          );
        })}
        {draft.contributors.length < MAX_CONTRIBUTORS && (
          <button
            type="button"
            onClick={() => set({ contributors: [...draft.contributors, { name: "", affiliation: "" }] })}
            className={`mt-3 ${secondary}`}
          >
            {t("Add another person")}
          </button>
        )}
      </fieldset>

      <div className="mt-4">
        <label className="flex items-start gap-2">
          <input
            type="checkbox"
            checked={draft.consent}
            onChange={(e) => set({ consent: e.target.checked })}
            aria-invalid={errors.consent ? true : undefined}
            aria-describedby={describe("consent")}
            className="mt-1.5"
          />
          <span>
            {t("The names and affiliations of all contributors may appear in the public programme; I have the consent of the further contributors.")}
            <RequiredMark />
          </span>
        </label>
        <FieldError id={id("consent-err")} message={err("consent")} />
      </div>

      <div className="mt-5 flex flex-wrap gap-3">
        <button type="submit" disabled={busy} className={primary}>
          {busy ? t("Sending …") : editing ? t("Save changes") : t("Submit contribution")}
        </button>
        <button type="button" onClick={onCancel} disabled={busy} className={secondary}>
          {t("Cancel")}
        </button>
      </div>
    </form>
  );
}
