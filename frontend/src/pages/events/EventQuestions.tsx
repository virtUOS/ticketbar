// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Fragen": extra questions of the registration form (name and
 *  e-mail are always asked), create/edit in a dialog, delete with confirmation. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Plus, X } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
import { createQuestion, deleteQuestion, listQuestions, patchQuestion } from "../../api/manage";
import type { Question, QuestionInput, QuestionKind } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, PageIntro, Select, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { localized } from "../../lib/i18nFields";
import { useApi } from "../../lib/useApi";
import { errorClass, labelClass, useEventContext } from "./EventEditor";

// t("Single choice") t("Multiple choice") t("Yes/No") t("Short text")
const KINDS: Record<QuestionKind, string> = {
  choice: "Single choice",
  multi: "Multiple choice",
  bool: "Yes/No",
  text: "Short text",
};
const hasOptions = (kind: QuestionKind) => kind === "choice" || kind === "multi";

function label(q: Pick<Question, "label_de" | "label_en">, lang: string) {
  return localized(q.label_de, q.label_en, lang);
}

export function EventQuestions() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => listQuestions(event.id), [event.id]);
  const [editing, setEditing] = useState<Question | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const published = event.status !== "draft";

  async function remove(q: Question) {
    const ok = await confirm({
      title: t("Delete the question \"{{label}}\"?", { label: label(q, i18n.language) }),
      body: published ? t("Answers already given stay stored but no longer appear in the export.") : undefined,
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteQuestion(event.id, q.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <PageIntro>
          {t("Name and e-mail address are always asked. Add further questions for the registration form here.")}
        </PageIntro>
        {!readOnly && (
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New question")}</AddLabel>
          </Button>
        )}
      </div>
      {published && (
        <p role="note" className="rounded-lg bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
          {t("The event is already published: new questions are only seen by future registrations.")}
        </p>
      )}
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no extra questions.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Question"), t("Type"), t("Options"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((q) => (
              <tr key={q.id} className={readOnly ? "" : "cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"}
                  onClick={readOnly ? undefined : () => setEditing(q)}>
                <td className="px-3 py-2">
                  <span className="font-medium">{label(q, i18n.language)}</span>
                  {q.required && <> <Badge tone="warn">{t("Required")}</Badge></>}
                </td>
                <td className="px-3 py-2">{t(KINDS[q.kind])}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{hasOptions(q.kind) ? q.options.join(", ") : "–"}</td>
                <td className="px-3 py-2">
                  {!readOnly && <RowActions onEdit={() => setEditing(q)} onDelete={() => void remove(q)} />}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {editing && data && (
        <QuestionDialog eventId={event.id} question={editing === "new" ? null : editing} questions={data}
                        onClose={() => setEditing(null)}
                        onSaved={() => { setEditing(null); reload(); }} />
      )}
    </div>
  );
}

type Form = Required<Pick<QuestionInput, "label_de" | "label_en" | "kind" | "options" | "required">>;
const FORM_FIELDS = ["label_de", "label_en", "kind", "options", "required"];

function QuestionDialog({ eventId, question, questions, onClose, onSaved }: {
  eventId: number; question: Question | null; questions: Question[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>(() => ({
    label_de: question?.label_de ?? "",
    label_en: question?.label_en ?? "",
    kind: question?.kind ?? "choice",
    options: question?.options.length ? question.options : ["", ""],
    required: question?.required ?? false,
  }));
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const set = (p: Partial<Form>) => setForm((f) => ({ ...f, ...p }));
  const labelError = [fieldError(fields, "label_de", t), fieldError(fields, "label_en", t)].filter(Boolean).join(" ");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    const input: QuestionInput = {
      ...form,
      label_de: form.label_de.trim(),
      label_en: form.label_en.trim(),
      options: hasOptions(form.kind) ? form.options.map((o) => o.trim()).filter(Boolean) : [],
    };
    try {
      if (question) await patchQuestion(eventId, question.id, input);
      else await createQuestion(eventId, { ...input, position: Math.max(0, ...questions.map((q) => q.position + 1)) });
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={question ? t("Edit question") : t("New question")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <div>
          <TranslatableField label={t("Question")} required labelClassName={labelClass}
                             hint={t("The German text is required.")}
                             values={{ de: form.label_de, en: form.label_en }}
                             onChange={(lang, value) => set({ [`label_${lang}`]: value } as Partial<Form>)} />
          {labelError && <span role="alert" className={errorClass}>{labelError}</span>}
        </div>
        <Field label={t("Type")} error={fieldError(fields, "kind", t)}
               hint={question ? t("The type cannot be changed once the question has been answered.") : undefined}>
          <Select value={form.kind} onChange={(e) => set({ kind: e.target.value as QuestionKind })}>
            {(Object.keys(KINDS) as QuestionKind[]).map((k) => <option key={k} value={k}>{t(KINDS[k])}</option>)}
          </Select>
        </Field>
        {hasOptions(form.kind) && (
          <OptionsInput options={form.options} onChange={(options) => set({ options })}
                        error={fieldError(fields, "options", t)} />
        )}
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.required} onChange={(e) => set({ required: e.target.checked })} />
          {t("Required")}
        </label>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}

/** One text input per option, add/remove; at least two options. */
function OptionsInput({ options, onChange, error }: {
  options: string[]; onChange: (options: string[]) => void; error?: string;
}) {
  const { t } = useTranslation();
  const update = (i: number, value: string) => onChange(options.map((o, j) => (j === i ? value : o)));
  return (
    <fieldset>
      <legend className={`mb-1 ${labelClass}`}>{t("Options")}</legend>
      <ul className="space-y-2">
        {options.map((o, i) => (
          <li key={i} className="flex items-center gap-2">
            <TextInput aria-label={t("Option {{n}}", { n: i + 1 })} value={o} maxLength={200}
                       onChange={(e) => update(i, e.target.value)} />
            <button type="button" disabled={options.length <= 2} title={t("Remove option")} aria-label={t("Remove option")}
                    onClick={() => onChange(options.filter((_, j) => j !== i))}
                    className="rounded-md p-2 text-slate-400 hover:bg-red-50 hover:text-red-600 disabled:opacity-30 dark:hover:bg-red-950/40">
              <X aria-hidden className="h-4 w-4" />
            </button>
          </li>
        ))}
      </ul>
      <Button className="mt-2" onClick={() => onChange([...options, ""])}>
        <span className="inline-flex items-center gap-1"><Plus aria-hidden className="h-4 w-4" />{t("Add option")}</span>
      </Button>
      <span className="mt-1 block text-xs text-slate-500">{t("At least two options.")}</span>
      {error && <span role="alert" className={errorClass}>{error}</span>}
    </fieldset>
  );
}
