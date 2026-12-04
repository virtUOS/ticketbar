// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Seiten": info pages (directions, hotels, ...) with order, visibility and
 *  publication; create/edit in a dialog, delete with confirmation. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowUp } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
// Statically imported, never via React.lazy (see the comment in EventEditor).
import { RichTextEditor } from "@basicbar/ui/rich-text-editor";
import { createPage, deletePage, listPages, orderPages, patchPage } from "../../api/manage";
import type { ManagedPage, PageInput, PageVisibility } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, PageHeader, Select, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { localized } from "../../lib/i18nFields";
import { moveId, suggestPageSlug } from "../../lib/pages";
import { useApi } from "../../lib/useApi";
import { errorClass, labelClass, useEventContext } from "./EventEditor";

const FORM_FIELDS = ["title_de", "title_en", "body_de", "body_en", "slug"] as const;

function pageTitle(p: Pick<ManagedPage, "title_de" | "title_en">, lang: string) {
  return localized(p.title_de, p.title_en, lang);
}

export function EventPages() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, readOnly } = useEventContext();
  const { data, error, loading, reload } = useApi(() => listPages(event.id), [event.id]);
  const [ordered, setOrdered] = useState<ManagedPage[] | null>(null);
  const [editing, setEditing] = useState<ManagedPage | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const pages = ordered ?? data;

  const refresh = () => { setOrdered(null); reload(); };

  async function move(page: ManagedPage, delta: -1 | 1) {
    if (!pages || busy) return;
    const ids = moveId(pages.map((p) => p.id), page.id, delta);
    setBusy(true);
    try {
      setOrdered(await orderPages(event.id, ids));
      setActionError(null);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  async function remove(page: ManagedPage) {
    const ok = await confirm({
      title: t("Delete the page \"{{title}}\"?", { title: pageTitle(page, i18n.language) }),
      body: t("The page disappears for everyone and cannot be restored."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deletePage(event.id, page.id);
      setActionError(null);
      refresh();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <div>
      <PageHeader
        title={t("Pages")}
        intro={t("Pages with further information, such as directions or hotels. Public pages appear as tabs on the event page; pages \"only for registered people\" are shown to confirmed participants under \"My registration\".")}
        actions={!readOnly && (
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New page")}</AddLabel>
          </Button>
        )}
      />
      <div className="space-y-4">
        <ErrorNote error={error ?? actionError} />
        {pages && pages.length === 0 && <EmptyState>{t("There are no pages yet.")}</EmptyState>}
        {pages && pages.length > 0 && (
          <Card>
            <Table head={[t("Title"), t("Visibility"), t("Status"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
              {pages.map((p, i) => (
                <tr key={p.id} className={readOnly ? "" : "cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"}
                    onClick={readOnly ? undefined : () => setEditing(p)}>
                  <td className="px-3 py-2">
                    <span className="font-medium">{pageTitle(p, i18n.language)}</span>
                    <div className="text-xs text-slate-500">{p.slug}</div>
                  </td>
                  <td className="px-3 py-2">
                    {p.visibility === "public" ? t("Public") : t("Only for registered people")}
                  </td>
                  <td className="px-3 py-2">
                    {p.is_published ? <Badge tone="ok">{t("Published")}</Badge> : <Badge>{t("Not published")}</Badge>}
                  </td>
                  <td className="px-3 py-2">
                    {!readOnly && (
                      <div className="flex flex-wrap items-center justify-end gap-1" onClick={(e) => e.stopPropagation()}>
                        <button type="button" disabled={busy || i === 0} onClick={() => void move(p, -1)}
                                title={t("Move up")} aria-label={t("Move \"{{title}}\" up", { title: pageTitle(p, i18n.language) })}
                                className="inline-flex items-center rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100">
                          <ArrowUp aria-hidden className="h-4 w-4" />
                        </button>
                        <button type="button" disabled={busy || i === pages.length - 1} onClick={() => void move(p, 1)}
                                title={t("Move down")} aria-label={t("Move \"{{title}}\" down", { title: pageTitle(p, i18n.language) })}
                                className="inline-flex items-center rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100">
                          <ArrowDown aria-hidden className="h-4 w-4" />
                        </button>
                        <RowActions onEdit={() => setEditing(p)} onDelete={() => void remove(p)} />
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </Table>
          </Card>
        )}
        {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      </div>
      {editing && pages && (
        <PageDialog eventId={event.id} page={editing === "new" ? null : editing} pages={pages}
                    onClose={() => setEditing(null)}
                    onSaved={() => { setEditing(null); refresh(); }} />
      )}
    </div>
  );
}

interface PageForm {
  slug: string;
  title_de: string;
  title_en: string;
  body_de: string;
  body_en: string;
  visibility: PageVisibility;
  is_published: boolean;
}

const emptyForm: PageForm = {
  slug: "", title_de: "", title_en: "", body_de: "", body_en: "", visibility: "public", is_published: false,
};

function PageDialog({ eventId, page, pages, onClose, onSaved }: {
  eventId: number; page: ManagedPage | null; pages: ManagedPage[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<PageForm>(() => (page ? { ...page } : emptyForm));
  // New pages: the slug follows the German title until it is edited by hand. Existing pages keep theirs.
  const [slugEdited, setSlugEdited] = useState(page !== null);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const otherSlugs = pages.filter((p) => p.id !== page?.id).map((p) => p.slug);

  const set = (p: Partial<PageForm>) => setForm((f) => ({ ...f, ...p }));
  const translated = (field: "title" | "body") => ({
    values: { de: form[`${field}_de`], en: form[`${field}_en`] },
    onChange: (lang: string, value: string) => {
      const patch = { [`${field}_${lang}`]: value } as Partial<PageForm>;
      if (field === "title" && lang === "de" && !slugEdited) patch.slug = suggestPageSlug(value, otherSlugs);
      set(patch);
    },
  });
  const translatedError = (field: string) => {
    const text = [fieldError(fields, `${field}_de`, t), fieldError(fields, `${field}_en`, t)].filter(Boolean).join(" ");
    return text ? <span role="alert" className={errorClass}>{text}</span> : null;
  };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    const input: PageInput = { ...form };
    try {
      // The server sanitises the body; the dialog closes and the list reloads from the server.
      if (page) await patchPage(eventId, page.id, input);
      else await createPage(eventId, input);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={page ? t("Edit page") : t("New page")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <div>
          <TranslatableField label={t("Title")} required labelClassName={labelClass}
                             hint={t("The German title is required.")} {...translated("title")} />
          {translatedError("title")}
        </div>
        <div>
          <TranslatableField
            label={t("Text")} labelClassName={labelClass} format="html" {...translated("body")}
            renderInput={({ value, onChange, id, lang, labelId }) => (
              <RichTextEditor key={lang} id={id} labelledBy={labelId} value={value} onChange={onChange} editable />
            )}
          />
          {translatedError("body")}
        </div>
        <Field label={t("Web address")} error={fieldError(fields, "slug", t)}
               hint={t("Only lower-case letters, digits and hyphens. Suggested from the title until you change it.")}>
          <TextInput value={form.slug} maxLength={60} autoComplete="off" spellCheck={false}
                     onChange={(e) => { setSlugEdited(true); set({ slug: e.target.value }); }} />
        </Field>
        <Field label={t("Visibility")}>
          <Select value={form.visibility} onChange={(e) => set({ visibility: e.target.value as PageVisibility })}>
            <option value="public">{t("Public")}</option>
            <option value="registered">{t("Only for registered people")}</option>
          </Select>
        </Field>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.is_published} onChange={(e) => set({ is_published: e.target.checked })} />
          {t("Published")}
        </label>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
