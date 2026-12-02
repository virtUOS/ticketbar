// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Fragen": extra questions of the registration form (name and
 *  e-mail are always asked), create/edit in a dialog, delete with confirmation. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  applyQuestionTemplate, createQuestion, deleteQuestion, listInquiries, listQuestions, listQuestionTemplates,
  patchQuestion, sendInquiry,
} from "../../api/manage";
import type { MessageStatus, Question, QuestionInput } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { QUESTION_FORM_FIELDS, QUESTION_KINDS, QuestionFields } from "../../components/QuestionFields";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, PageIntro, Select, Table,
} from "../../components/ui";
import { errorFields } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { answeredText, canSendInquiry, defaultInquiryStatuses } from "../../lib/inquiries";
import { MESSAGE_STATUSES } from "../../lib/messages";
import { statusLabel } from "../../lib/status";
import { localized } from "../../lib/i18nFields";
import { emptyQuestionForm, englishOptionsIncomplete, formToInput, hasOptions, questionToForm, type QuestionFormValue } from "../../lib/questions";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";
import { audienceText } from "./EventMessages";

function label(q: Pick<Question, "label_de" | "label_en">, lang: string) {
  return localized(q.label_de, q.label_en, lang);
}

export function EventQuestions() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => listQuestions(event.id), [event.id]);
  const [editing, setEditing] = useState<Question | "new" | null>(null);
  const [inquiring, setInquiring] = useState<Question | null>(null);
  const canInquire = canSendInquiry(event, readOnly);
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
                  {!q.in_form && <> <Badge>{t("Follow-up only")}</Badge></>}
                  {q.answered !== undefined && q.answer_base !== undefined && (
                    <div className="text-xs text-slate-500">{answeredText(q.answered, q.answer_base, t)}</div>
                  )}
                </td>
                <td className="px-3 py-2">{t(QUESTION_KINDS[q.kind])}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{hasOptions(q.kind) ? q.options.join(", ") : "–"}</td>
                <td className="px-3 py-2">
                  <div className="flex flex-wrap items-center justify-end gap-2">
                    {canInquire && (
                      <Button onClick={(e) => { e.stopPropagation(); setInquiring(q); }}>{t("Send as follow-up question")}</Button>
                    )}
                    {!readOnly && <RowActions onEdit={() => setEditing(q)} onDelete={() => void remove(q)} />}
                  </div>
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
      {inquiring && (
        <InquiryDialog eventId={event.id} question={inquiring} canSend={canInquire}
                       onClose={() => setInquiring(null)} onSent={reload} />
      )}
    </div>
  );
}

/** Send one question as a follow-up to the people who have not answered it, plus the earlier ones. */
function InquiryDialog({ eventId, question, canSend, onClose, onSent }: {
  eventId: number; question: Question; canSend: boolean; onClose: () => void; onSent: () => void;
}) {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { data, error: loadError, reload } = useApi(() => listInquiries(eventId, question.id), [eventId, question.id]);
  const [statuses, setStatuses] = useState<MessageStatus[]>(defaultInquiryStatuses);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ count: number; skipped: number } | null>(null);
  const toggle = (s: MessageStatus) =>
    setStatuses((cur) => (cur.includes(s) ? cur.filter((x) => x !== s) : [...cur, s]));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!statuses.length || busy) return;
    const ok = await confirm({
      title: t("Send the question \"{{label}}\" as a follow-up?", { label: label(question, i18n.language) }),
      body: t("The question goes by e-mail to everyone in the chosen groups who has not answered it yet and cannot be withdrawn."),
      confirmLabel: t("Send"),
      destructive: true,
    });
    if (!ok) return;
    setBusy(true);
    try {
      const sent = await sendInquiry(eventId, question.id, { audience: "statuses", statuses });
      setError(null);
      setResult({ count: sent.inquiry.recipient_count, skipped: sent.skipped });
      reload();
      onSent();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog title={t("Follow-up question")} onClose={onClose} wide>
      <div className="space-y-4">
        <p className="font-medium">{label(question, i18n.language)}</p>
        <ErrorNote error={error ?? loadError} />
        {result && (
          <div role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">
            <p>{t("Will be sent to {{count}} people within the next few minutes.", { count: result.count })}</p>
            {result.skipped > 0 && (
              <p className="mt-1">
                {t("{{count}} selected people were skipped (cancelled, declined or e-mail not confirmed).", { count: result.skipped })}
              </p>
            )}
          </div>
        )}
        {canSend && (
          <form className="space-y-3" onSubmit={submit} noValidate>
            <fieldset>
              <legend className="text-sm font-medium text-slate-700 dark:text-slate-300">{t("Recipients")}</legend>
              <div className="mt-1 flex flex-wrap gap-x-5 gap-y-1">
                {MESSAGE_STATUSES.map((s) => (
                  <label key={s} className="flex items-center gap-2 text-sm">
                    <input type="checkbox" checked={statuses.includes(s)} onChange={() => toggle(s)} />
                    {statusLabel(s, false, t)}
                  </label>
                ))}
              </div>
              <p className="mt-1 text-xs text-slate-500">{t("People who already answered will not receive a mail.")}</p>
            </fieldset>
            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={busy || statuses.length === 0}>{t("Send")}</Button>
            </div>
          </form>
        )}
        <div>
          <h3 className="mb-2 text-sm font-semibold">{t("Earlier follow-up questions")}</h3>
          {data && data.length === 0 && <p className="text-sm text-slate-500">{t("Not sent as a follow-up yet.")}</p>}
          {data && data.length > 0 && (
            <Table head={[t("Sent on"), t("Recipients"), t("Count"), t("Author")]}>
              {data.map((i) => (
                <tr key={i.id}>
                  <td className="whitespace-nowrap px-3 py-2">{formatDateTime(i.created_at, i18n.language)}</td>
                  <td className="px-3 py-2">{audienceText(i, t)}</td>
                  <td className="px-3 py-2">{i.sent_count} / {i.recipient_count}</td>
                  <td className="px-3 py-2">{i.author_name || "–"}</td>
                </tr>
              ))}
            </Table>
          )}
        </div>
        <div className="flex justify-end"><Button onClick={onClose}>{t("Close")}</Button></div>
      </div>
    </Dialog>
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
