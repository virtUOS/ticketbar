// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Admin → organizers (system admins): create, edit, delete. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { Settings, UserCog } from "lucide-react";
import { createOrganizer, deleteOrganizer, listFolders, listOrganizers, patchOrganizer } from "../../api/manage";
import type { Organizer } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { KebabMenu } from "../../components/KebabMenu";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Button, Card, EmptyState, ErrorNote, Field, PageHeader, Select, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { folderOptions } from "../../lib/folders";
import { slugify } from "../../lib/slug";
import { useApi } from "../../lib/useApi";

type Form = { slug: string; name: string; contact_email: string; consent_label: string; retention_days: number; folder: number | null };
const EMPTY: Form = { slug: "", name: "", contact_email: "", consent_label: "", retention_days: 180, folder: null };
const FORM_FIELDS = ["slug", "name", "contact_email", "consent_label", "retention_days", "folder"];

export function Organizers() {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const navigate = useNavigate();
  const { data, error, loading, reload } = useApi(listOrganizers, []);
  const [editing, setEditing] = useState<Organizer | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  async function remove(o: Organizer) {
    const ok = await confirm({
      title: t("Delete the organizer \"{{name}}\"?", { name: o.name }),
      body: t("Its unused venues, its admins and its group permissions are deleted too. An organizer with events cannot be deleted."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteOrganizer(o.slug);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <>
      <PageHeader
        title={t("Organizers")}
        intro={t("Organizers are institutions such as HOI or KM. Every event, venue and consent belongs to one organizer. Create organizers here and then name their admins.")}
        actions={
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New organizer")}</AddLabel>
          </Button>
        }
      />
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no organizers yet.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Name"), t("Short name"), t("Contact address"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((o) => (
              <tr key={o.slug} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"
                  onClick={() => setEditing(o)}>
                <td className="px-3 py-2 font-medium">{o.name}</td>
                <td className="px-3 py-2 font-mono text-xs text-slate-500">{o.slug}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">{o.contact_email}</td>
                <td className="px-3 py-2">
                  <RowActions onEdit={() => setEditing(o)} onDelete={() => void remove(o)}>
                    <KebabMenu items={[
                      { label: t("Open setup"), icon: Settings, onClick: () => navigate(`/einrichtung/${encodeURIComponent(o.slug)}/orte`) },
                      { label: t("Manage members"), icon: UserCog, onClick: () => navigate(`/einrichtung/${encodeURIComponent(o.slug)}/mitglieder`) },
                    ]} />
                  </RowActions>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {editing && (
        <OrganizerDialog organizer={editing === "new" ? null : editing}
                         onClose={() => setEditing(null)}
                         onSaved={() => { setEditing(null); reload(); }} />
      )}
    </>
  );
}

function OrganizerDialog({ organizer, onClose, onSaved }: {
  organizer: Organizer | null; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>(organizer ? {
    slug: organizer.slug, name: organizer.name, contact_email: organizer.contact_email, consent_label: organizer.consent_label,
    retention_days: organizer.retention_days, folder: organizer.folder,
  } : EMPTY);
  const { data: folders, error: foldersError } = useApi(listFolders, []);
  // While creating, the slug follows the name until it is edited by hand.
  const [slugTouched, setSlugTouched] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const set = (patch: Partial<Form>) => setForm((f) => ({ ...f, ...patch }));

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      if (organizer) {
        const { slug: _slug, ...patch } = form;
        await patchOrganizer(organizer.slug, patch);
      } else {
        await createOrganizer(form);
      }
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={organizer ? t("Edit organizer") : t("New organizer")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <Field label={t("Name")} error={fieldError(fields, "name", t)}>
          <TextInput required maxLength={200} value={form.name}
                     onChange={(e) => set(organizer || slugTouched
                       ? { name: e.target.value }
                       : { name: e.target.value, slug: slugify(e.target.value) })} />
        </Field>
        <Field label={t("Short name")} error={fieldError(fields, "slug", t)}
               hint={organizer
                 ? t("Part of the web addresses of the setup pages; cannot be changed.")
                 : t("Lower-case letters, digits and hyphens. Part of the web addresses of the setup pages; cannot be changed later.")}>
          <TextInput required maxLength={50} value={form.slug} disabled={!!organizer} className="font-mono"
                     onChange={(e) => { setSlugTouched(true); set({ slug: e.target.value }); }} />
        </Field>
        <Field label={t("Contact address")} error={fieldError(fields, "contact_email", t)}
               hint={t("Default contact for participants; each event can name its own.")}>
          <TextInput required type="email" value={form.contact_email}
                     onChange={(e) => set({ contact_email: e.target.value })} />
        </Field>
        <Field label={t("Name in consents")} error={fieldError(fields, "consent_label", t)}
               hint={t("Used in consent texts, e.g. \"HOI may invite me to follow-up events\".")}>
          <TextInput required maxLength={200} value={form.consent_label}
                     onChange={(e) => set({ consent_label: e.target.value })} />
        </Field>
        <Field label={t("Retention period (days)")} error={fieldError(fields, "retention_days", t)}
               hint={t("Personal data of an event is deleted this many days after it ends (30 to 3650). Only anonymous counts remain.")}>
          <TextInput required type="number" min={30} max={3650} value={form.retention_days}
                     onChange={(e) => set({ retention_days: Number(e.target.value) })} />
        </Field>
        <ErrorNote error={foldersError} />
        <Field label={t("Folder")} error={fieldError(fields, "folder", t)}
               hint={t("Where the organizer appears in the directory on the public start page.")}>
          <Select value={form.folder ?? ""} disabled={!folders}
                  onChange={(e) => set({ folder: e.target.value === "" ? null : Number(e.target.value) })}>
            <option value="">{t("No folder (top level)")}</option>
            {folderOptions(folders ?? []).map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
          </Select>
        </Field>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
