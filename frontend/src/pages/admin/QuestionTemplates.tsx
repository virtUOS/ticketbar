// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Admin → question templates (system admins): standard questions every team can copy into its form. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { Eye, EyeOff } from "lucide-react";
import {
  createQuestionTemplate, deleteQuestionTemplate, listQuestionTemplates, patchQuestionTemplate,
} from "../../api/manage";
import type { QuestionTemplate } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { KebabMenu } from "../../components/KebabMenu";
import { QUESTION_FORM_FIELDS, QUESTION_KINDS, QuestionFields } from "../../components/QuestionFields";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, PageHeader, Table,
} from "../../components/ui";
import { errorFields } from "../../lib/errors";
import { localized } from "../../lib/i18nFields";
import { emptyQuestionForm, englishOptionsIncomplete, formToInput, hasOptions, questionToForm, type QuestionFormValue } from "../../lib/questions";
import { useApi } from "../../lib/useApi";

/** English texts exist for the label, the hint (if any) and, where there are options, for every option. */
function hasEnglish(q: QuestionTemplate) {
  if (!q.label_en) return false;
  if (q.hint_de && !q.hint_en) return false;
  return !hasOptions(q.kind) || (q.options.length > 0 && q.options_en.length === q.options.length);
}

export function QuestionTemplates() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { data, error, loading, reload } = useApi(listQuestionTemplates, []);
  const [editing, setEditing] = useState<QuestionTemplate | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  async function toggleActive(q: QuestionTemplate) {
    try {
      await patchQuestionTemplate(q.id, { is_active: !q.is_active });
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  async function remove(q: QuestionTemplate) {
    const ok = await confirm({
      title: t("Delete template?"),
      body: t("Questions already copied stay unchanged."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteQuestionTemplate(q.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <>
      <PageHeader
        title={t("Question templates")}
        intro={t("Standard questions that every team can copy into its registration form with one click. Changes only affect future copies.")}
        actions={
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New template")}</AddLabel>
          </Button>
        }
      />
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no question templates yet.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[
            t("Question"), t("Type"), t("Options"), t("Languages"),
            <span key="a" className="sr-only">{t("Actions")}</span>,
          ]}>
            {data.map((q) => (
              <tr key={q.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"
                  onClick={() => setEditing(q)}>
                <td className="px-3 py-2">
                  <span className="font-medium">{localized(q.label_de, q.label_en, i18n.language)}</span>
                  {!q.is_active && <> <Badge tone="muted">{t("Hidden")}</Badge></>}
                </td>
                <td className="px-3 py-2">{t(QUESTION_KINDS[q.kind])}</td>
                <td className="px-3 py-2">{hasOptions(q.kind) ? q.options.length : "–"}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">
                  {hasEnglish(q) ? t("de/en") : t("de only")}
                </td>
                <td className="px-3 py-2">
                  <RowActions onEdit={() => setEditing(q)} onDelete={() => void remove(q)}>
                    <KebabMenu items={[
                      q.is_active
                        ? { label: t("Hide"), icon: EyeOff, onClick: () => void toggleActive(q) }
                        : { label: t("Show"), icon: Eye, onClick: () => void toggleActive(q) },
                    ]} />
                  </RowActions>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {editing && data && (
        <TemplateDialog template={editing === "new" ? null : editing} templates={data}
                        onClose={() => setEditing(null)}
                        onSaved={() => { setEditing(null); reload(); }} />
      )}
    </>
  );
}

function TemplateDialog({ template, templates, onClose, onSaved }: {
  template: QuestionTemplate | null; templates: QuestionTemplate[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<QuestionFormValue>(() => (template ? questionToForm(template) : emptyQuestionForm()));
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    const input = formToInput(form);
    try {
      if (template) await patchQuestionTemplate(template.id, input);
      else await createQuestionTemplate({ ...input, position: Math.max(0, ...templates.map((q) => q.position + 1)) });
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={template ? t("Edit template") : t("New template")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={QUESTION_FORM_FIELDS} />
        <QuestionFields value={form} onChange={setForm} fields={errorFields(error)} />
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving || (hasOptions(form.kind) && englishOptionsIncomplete(form.options))}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
