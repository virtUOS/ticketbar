// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { PublicError, register } from "../api";
import { scrollParentTo } from "../embed";
import { useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import { createSubmitGuard } from "../lib/submitGuard";
import {
  buildBody,
  emptyValues,
  fieldErrorsFromServer,
  prefillFromProof,
  validate,
  type AnswerValue,
  type FormValues,
  type PublicEvent,
  type RegisterResult,
} from "../lib/form";
import type { UniProof } from "../lib/uniLogin";
import { FieldError, INPUT, QuestionField, RequiredMark } from "./QuestionField";

/** Form field key to the id of its input/group. */
function fieldId(key: string): string {
  return key.startsWith("q") ? `q-${key.slice(1)}` : `f-${key}`;
}

export function RegistrationForm({
  event,
  code,
  embed,
  proof,
  onDone,
  onError,
  preview = false,
}: {
  event: PublicEvent;
  code: string;
  embed: boolean;
  /** University login: e-mail fixed to the login's, sent as header. */
  proof: UniProof | null;
  onDone: (result: RegisterResult) => void;
  /** Every failed registration's code (the page drops an expired proof). */
  onError: (code: string) => void;
  /** Preview: required fields are still checked, but nothing is ever sent. */
  preview?: boolean;
}) {
  const t = useT();
  const lang = useLang();
  const [values, setValues] = useState<FormValues>(() => emptyValues(event, code, proof));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [summary, setSummary] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const guard = useMemo(createSubmitGuard, []);
  const summaryRef = useRef<HTMLDivElement>(null);
  const [summaryTick, setSummaryTick] = useState(0);

  // Focus the summary whenever a submit produced one (also for repeated failures).
  useEffect(() => {
    const el = summaryRef.current;
    if (!el || summaryTick === 0) return;
    el.focus();
    if (embed) scrollParentTo(el.getBoundingClientRect().top + window.scrollY);
  }, [summaryTick, embed]);

  // A login after the form was filled in: keep what was typed, fill in the rest.
  useEffect(() => {
    if (proof) setValues((v) => prefillFromProof(v, proof));
  }, [proof]);

  const set = <K extends keyof FormValues>(key: K, value: FormValues[K]) =>
    setValues((v) => ({ ...v, [key]: value }));
  const setAnswer = (id: number, value: AnswerValue) =>
    setValues((v) => ({ ...v, answers: { ...v.answers, [String(id)]: value } }));

  const fail = (text: string, fields: Record<string, string>) => {
    setSummary(text);
    setErrors(fields);
    setSummaryTick((n) => n + 1);
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (busy || guard.pending) return;
    const found = validate(values, event);
    if (Object.keys(found).length > 0) {
      fail(t("Please check your entries."), Object.fromEntries(Object.entries(found).map(([k, m]) => [k, t(m)])));
      return;
    }
    setSummary(null);
    setErrors({});
    if (preview) return;
    setBusy(true);
    try {
      const outcome = await guard.run(() =>
        register<RegisterResult>(event.slug, buildBody(values, event, lang, proof), proof?.proof),
      );
      if (outcome.ran) onDone(outcome.value);
    } catch (err) {
      onError(err instanceof PublicError ? err.code : "network");
      if (err instanceof PublicError && err.code === "invalid") {
        const mapped = fieldErrorsFromServer(err.fields);
        fail(
          t("Please check your entries."),
          Object.fromEntries(Object.entries(mapped.fields).map(([k, m]) => [k, t(m)])),
        );
      } else if (err instanceof PublicError) {
        fail(publicErrorText(err.code, t, err.retryAfter), {});
      } else {
        fail(publicErrorText("network", t), {});
      }
      setBusy(false);
    }
  }

  const labelFor = (key: string): string => {
    if (key === "title") return t("Title");
    if (key === "firstName") return t("First name");
    if (key === "lastName") return t("Last name");
    if (key === "email") return t("E-mail");
    if (key === "companions") return t("Companions");
    const q = event.questions.find((x) => `q${x.id}` === key);
    return q ? q.label : key;
  };
  const errorKeys = Object.keys(errors);

  return (
    <form onSubmit={submit} noValidate className="mt-4">
      <div aria-live="polite">
        {summary && (
          <div
            ref={summaryRef}
            tabIndex={-1}
            className="mb-4 rounded-md border border-red-700 bg-red-50 p-3 text-red-900 dark:border-red-400 dark:bg-red-950 dark:text-red-100"
          >
            <p className="font-medium">{summary}</p>
            {errorKeys.length > 0 && (
              <ul className="mt-1 list-disc pl-5">
                {errorKeys.map((key) => (
                  <li key={key}>
                    <a href={`#${fieldId(key)}`} className="underline">
                      {labelFor(key)}
                    </a>
                    : {errors[key]}
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>

      <p className="text-sm text-slate-600 dark:text-slate-300">{t("Fields marked with * are required.")}</p>

      <div className="mt-3">
        <label htmlFor="f-title" className="font-medium">
          {t("Title")}
        </label>
        <input
          id="f-title"
          type="text"
          autoComplete="honorific-prefix"
          list="f-title-options"
          maxLength={50}
          value={values.title}
          onChange={(e) => set("title", e.target.value)}
          aria-invalid={errors.title ? true : undefined}
          aria-describedby={errors.title ? "f-title-hint f-title-err" : "f-title-hint"}
          className={`${INPUT} sm:w-40`}
        />
        <datalist id="f-title-options">
          <option value="Dr." />
          <option value="Prof." />
          <option value="Prof. Dr." />
        </datalist>
        <p id="f-title-hint" className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          {t("Optional, e.g. “Dr.”")}
        </p>
        <FieldError id="f-title-err" message={errors.title} />
      </div>

      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="f-firstName" className="font-medium">
            {t("First name")}
            <RequiredMark />
          </label>
          <input
            id="f-firstName"
            type="text"
            autoComplete="given-name"
            maxLength={70}
            value={values.firstName}
            onChange={(e) => set("firstName", e.target.value)}
            aria-required="true"
            aria-invalid={errors.firstName ? true : undefined}
            aria-describedby={errors.firstName ? "f-firstName-err" : undefined}
            className={INPUT}
          />
          <FieldError id="f-firstName-err" message={errors.firstName} />
        </div>
        <div>
          <label htmlFor="f-lastName" className="font-medium">
            {t("Last name")}
            <RequiredMark />
          </label>
          <input
            id="f-lastName"
            type="text"
            autoComplete="family-name"
            maxLength={70}
            value={values.lastName}
            onChange={(e) => set("lastName", e.target.value)}
            aria-required="true"
            aria-invalid={errors.lastName ? true : undefined}
            aria-describedby={errors.lastName ? "f-lastName-err" : undefined}
            className={INPUT}
          />
          <FieldError id="f-lastName-err" message={errors.lastName} />
        </div>
      </div>

      <div className="mt-4">
        <label htmlFor="f-email" className="font-medium">
          {t("E-mail")}
          <RequiredMark />
        </label>
        <input
          id="f-email"
          type="email"
          autoComplete="email"
          value={proof ? proof.email : values.email}
          onChange={(e) => set("email", e.target.value)}
          readOnly={proof !== null}
          aria-required="true"
          aria-invalid={errors.email ? true : undefined}
          aria-describedby={
            [proof ? "f-email-hint" : "", errors.email ? "f-email-err" : ""].filter(Boolean).join(" ") || undefined
          }
          className={`${INPUT} read-only:bg-slate-100 dark:read-only:bg-slate-800`}
        />
        {proof && (
          <p id="f-email-hint" className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {t("Taken from your university login.")}
          </p>
        )}
        <FieldError id="f-email-err" message={errors.email} />
      </div>

      {event.max_companions > 0 && (
        <div className="mt-4">
          <label htmlFor="f-companions" className="font-medium">
            {t("Number of companions")}
          </label>
          <input
            id="f-companions"
            type="number"
            min={0}
            max={event.max_companions}
            inputMode="numeric"
            value={values.companions}
            onChange={(e) => set("companions", e.target.value)}
            aria-invalid={errors.companions ? true : undefined}
            aria-describedby={errors.companions ? "f-companions-err f-companions-hint" : "f-companions-hint"}
            className={`${INPUT} sm:w-32`}
          />
          <p id="f-companions-hint" className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            {t("At most {{max}}.", { max: event.max_companions })}
          </p>
          <FieldError id="f-companions-err" message={errors.companions} />
          {Number(values.companions) > 0 && (
            <div className="mt-3">
              <label htmlFor="f-companion-names" className="font-medium">
                {t("Names of your companions")}
              </label>
              <textarea
                id="f-companion-names"
                rows={2}
                value={values.companionNames}
                onChange={(e) => set("companionNames", e.target.value)}
                className={INPUT}
              />
            </div>
          )}
        </div>
      )}

      {event.questions.map((q) => (
        <QuestionField
          key={q.id}
          question={q}
          value={values.answers[String(q.id)]}
          error={errors[`q${q.id}`]}
          onChange={(v) => setAnswer(q.id, v)}
        />
      ))}

      {/* Honeypot: hidden from sight and assistive tech, skipped by keyboard. */}
      <div aria-hidden="true" style={{ position: "absolute", left: "-10000px", width: 1, height: 1, overflow: "hidden" }}>
        <label>
          Website
          <input
            type="text"
            name="website"
            tabIndex={-1}
            autoComplete="off"
            value={values.website}
            onChange={(e) => set("website", e.target.value)}
          />
        </label>
      </div>

      <button
        type="submit"
        disabled={busy}
        // In the preview the button stays focusable so the check above can run; it never sends.
        aria-disabled={preview ? true : undefined}
        aria-describedby={preview ? "f-preview-hint" : undefined}
        className={`mt-6 rounded-md bg-brand-600 px-5 py-2.5 font-semibold text-white disabled:opacity-60 ${
          preview ? "opacity-60" : "hover:bg-brand-700"
        }`}
      >
        {busy ? t("Sending …") : t("Register")}
      </button>
      {preview && (
        <p id="f-preview-hint" className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          {t("Not possible in the preview")}
        </p>
      )}
    </form>
  );
}
