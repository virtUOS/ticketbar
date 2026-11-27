// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Fragen": extra questions of the registration form (name and
 *  e-mail are always asked), create/edit in a dialog, delete with confirmation. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  applyQuestionTemplate, createQuestion, deleteQuestion, listQuestions, listQuestionTemplates, patchQuestion,
} from "../../api/manage";
import type { Question, QuestionInput } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { QUESTION_FORM_FIELDS, QUESTION_KINDS, QuestionFields } from "../../components/QuestionFields";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, PageIntro, Select, Table,
} from "../../components/ui";
import { errorFields } from "../../lib/errors";
import { localized } from "../../lib/i18nFields";
import { emptyQuestionForm, englishOptionsIncomplete, formToInput, hasOptions, questionToForm, type QuestionFormValue } from "../../lib/questions";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";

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
  // Templates are optional: any failure (e.g. 403 without a management role) just hides the menu.
  const { data: templates } = useApi(() => (readOnly ? Promise.resolve([]) : listQuestionTemplates().catch(() => [])), [readOnly]);
  const activeTemplates = (templates ?? []).filter((tpl) => tpl.is_active);
  const [applying, setApplying] = useState(false);

  async function applyTemplate(id: number) {
    setApplying(true);
    setActionError(null);
    try {
      const created = await applyQuestionTemplate(event.id, id);
      reload();
      setEditing(created);
    } catch (err) {
      setActionError(err);
    } finally {
      setApplying(false);
    }
  }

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
          <div className="flex flex-wrap items-center gap-2">
            {activeTemplates.length > 0 && (
              <Select aria-label={t("From template")} className="!w-auto" value="" disabled={applying}
                      onChange={(e) => { if (e.target.value) void applyTemplate(Number(e.target.value)); }}>
                <option value="">{t("From template")}</option>
                {activeTemplates.map((tpl) => (
                  <option key={tpl.id} value={tpl.id}>{`${label(tpl, i18n.language)} (${t(QUESTION_KINDS[tpl.kind])})`}</option>
                ))}
              </Select>
            )}
            <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
              <AddLabel>{t("New question")}</AddLabel>
            </Button>
          </div>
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
                <td className="px-3 py-2">{t(QUESTION_KINDS[q.kind])}</td>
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

function QuestionDialog({ eventId, question, questions, onClose, onSaved }: {
  eventId: number; question: Question | null; questions: Question[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<QuestionFormValue>(() => (question ? questionToForm(question) : emptyQuestionForm()));
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    const input: QuestionInput = formToInput(form);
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
        <ErrorNote error={error} shownFields={QUESTION_FORM_FIELDS} />
        <QuestionFields value={form} onChange={setForm} fields={errorFields(error)}
                        kindHint={question ? t("The type cannot be changed once the question has been answered.") : undefined} />
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving || (hasOptions(form.kind) && englishOptionsIncomplete(form.options))}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
