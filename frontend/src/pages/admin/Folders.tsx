// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Admin → folders of the public start page (system admins): create, edit, delete. */
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { createFolder, deleteFolder, listFolders, patchFolder } from "../../api/manage";
import type { Folder } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Button, Card, EmptyState, ErrorNote, Field, PageHeader, Select, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { folderOptions } from "../../lib/folders";
import { slugify } from "../../lib/slug";
import { useApi } from "../../lib/useApi";

type Form = { name: string; slug: string; parent: number | null };
const FORM_FIELDS = ["name", "slug", "parent"];

export function Folders() {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const { data, error, loading, reload } = useApi(listFolders, []);
  const [editing, setEditing] = useState<Folder | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const rows = useMemo(() => {
    const byId = new Map((data ?? []).map((f) => [f.id, f]));
    return folderOptions(data ?? []).map((o) => ({ folder: byId.get(o.id)!, depth: o.depth }));
  }, [data]);

  async function remove(f: Folder) {
    const ok = await confirm({
      title: t("Delete the folder \"{{name}}\"?", { name: f.name }),
      body: t("Only empty folders can be deleted."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteFolder(f.id);
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <>
      <PageHeader
        title={t("Folders")}
        intro={t("Folders sort the organizers on the public start page, e.g. university › faculty › institute. They have no rights or settings. At most three levels.")}
        actions={
          <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
            <AddLabel>{t("New folder")}</AddLabel>
          </Button>
        }
      />
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no folders yet.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Name"), t("Short name"), t("Contents"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {rows.map(({ folder: f, depth }) => (
              <tr key={f.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"
                  onClick={() => setEditing(f)}>
                <td className="py-2 pr-3 font-medium" style={{ paddingLeft: `${0.75 + (depth - 1) * 1.5}rem` }}>{f.name}</td>
                <td className="px-3 py-2 font-mono text-xs text-slate-500">{f.slug}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">
                  {t("{{subfolders}}, {{organizers}}", {
                    subfolders: t("{{count}} subfolders", { count: f.children_count }),
                    organizers: t("{{count}} organizers", { count: f.organizers_count }),
                  })}
                </td>
                <td className="px-3 py-2">
                  <RowActions onEdit={() => setEditing(f)} onDelete={() => void remove(f)} />
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {editing && (
        <FolderDialog folder={editing === "new" ? null : editing} folders={data ?? []}
                      onClose={() => setEditing(null)}
                      onSaved={() => { setEditing(null); reload(); }} />
      )}
    </>
  );
}

function FolderDialog({ folder, folders, onClose, onSaved }: {
  folder: Folder | null; folders: Folder[]; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>(folder
    ? { name: folder.name, slug: folder.slug, parent: folder.parent }
    : { name: "", slug: "", parent: null });
  // While creating, the slug follows the name until it is edited by hand.
  const [slugTouched, setSlugTouched] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const set = (patch: Partial<Form>) => setForm((f) => ({ ...f, ...patch }));
  const parents = folderOptions(folders, { exclude: folder?.id, maxDepth: 2 });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      if (folder) await patchFolder(folder.id, form);
      else await createFolder(form);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={folder ? t("Edit folder") : t("New folder")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <Field label={t("Name")} error={fieldError(fields, "name", t)}>
          <TextInput required maxLength={200} value={form.name}
                     onChange={(e) => set(folder || slugTouched
                       ? { name: e.target.value }
                       : { name: e.target.value, slug: slugify(e.target.value) })} />
        </Field>
        <Field label={t("Short name")} error={fieldError(fields, "slug", t)}
               hint={folder
                 ? t("Part of the public web address /f/…. Links to the old address stop working when you change it.")
                 : t("Lower-case letters, digits and hyphens. Part of the public web address /f/….")}>
          <TextInput required maxLength={50} value={form.slug} className="font-mono"
                     onChange={(e) => { setSlugTouched(true); set({ slug: e.target.value }); }} />
        </Field>
        <Field label={t("Parent folder")} error={fieldError(fields, "parent", t)}>
          <Select value={form.parent ?? ""}
                  onChange={(e) => set({ parent: e.target.value === "" ? null : Number(e.target.value) })}>
            <option value="">{t("No parent folder")}</option>
            {parents.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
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
