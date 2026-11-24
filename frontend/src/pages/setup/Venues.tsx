// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Setup → venues of one organizer: create, edit, (de)activate, delete. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useParams } from "react-router-dom";
import { Power, PowerOff } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
import { ApiError } from "../../api/client";
import { createVenue, deleteVenue, listVenues, patchVenue } from "../../api/manage";
import type { Venue, VenueInput } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { KebabMenu } from "../../components/KebabMenu";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, Table, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { localized } from "../../lib/i18nFields";
import { useApi } from "../../lib/useApi";
import { SetupShell } from "./SetupShell";

type Form = Required<VenueInput>;
const EMPTY: Form = {
  name_de: "", name_en: "", directions_de: "", directions_en: "", accessibility_de: "", accessibility_en: "",
  street: "", postal_code: "", city: "", room: "", map_url: "", is_active: true,
};
const FORM_FIELDS = Object.keys(EMPTY);
const errorClass = "mt-1 block text-xs text-red-700 dark:text-red-400";

/** Venue name in the UI language, German as fallback. */
function venueName(v: Pick<Venue, "name_de" | "name_en">, lang: string) {
  return localized(v.name_de, v.name_en, lang);
}

export function Venues() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const org = useParams().org ?? "";
  const { data, error, loading, reload } = useApi(() => listVenues(org), [org]);
  const [editing, setEditing] = useState<Venue | "new" | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  async function setActive(v: Venue, active: boolean) {
    try {
      await patchVenue(v.id, { is_active: active });
      setActionError(null);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  async function remove(v: Venue) {
    const name = venueName(v, i18n.language);
    const ok = await confirm({
      title: t("Delete the venue \"{{name}}\"?", { name }),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteVenue(v.id);
      setActionError(null);
      reload();
    } catch (err) {
      if (!(err instanceof ApiError && err.code === "venue_in_use")) {
        setActionError(err);
        return;
      }
      if (!v.is_active) {
        setActionError(t("The venue is still used by events and cannot be deleted. It is already inactive."));
        return;
      }
      // Used by events: offer to deactivate it instead (events keep it, new ones cannot pick it).
      const deactivate = await confirm({
        title: t("The venue \"{{name}}\" is still in use", { name }),
        body: t("Events use this venue, so it cannot be deleted. Deactivate it instead? Existing events keep it; new events can no longer choose it."),
        confirmLabel: t("Deactivate instead"),
      });
      if (deactivate) await setActive(v, false);
    }
  }

  return (
    <SetupShell
      title={t("Venues")}
      intro={t("Venues are the places where this organizer's events take place. Inactive venues stay with existing events but cannot be chosen for new ones.")}
      actions={
        <Button variant="primary" onClick={() => { setActionError(null); setEditing("new"); }}>
          <AddLabel>{t("New venue")}</AddLabel>
        </Button>
      }
    >
      <ErrorNote error={error ?? actionError} />
      {data && data.length === 0 && <EmptyState>{t("There are no venues yet.")}</EmptyState>}
      {data && data.length > 0 && (
        <Card>
          <Table head={[t("Name"), t("Address"), t("Status"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {data.map((v) => (
              <tr key={v.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50"
                  onClick={() => setEditing(v)}>
                <td className="px-3 py-2 font-medium">{venueName(v, i18n.language)}</td>
                <td className="px-3 py-2 text-slate-600 dark:text-slate-300">
                  {[v.street, [v.postal_code, v.city].filter(Boolean).join(" "), v.room].filter(Boolean).join(", ")}
                </td>
                <td className="px-3 py-2">
                  {v.is_active ? <Badge tone="ok">{t("Active")}</Badge> : <Badge tone="muted">{t("Inactive")}</Badge>}
                </td>
                <td className="px-3 py-2">
                  <RowActions onEdit={() => setEditing(v)} onDelete={() => void remove(v)}>
                    <KebabMenu items={[v.is_active
                      ? { label: t("Deactivate"), icon: PowerOff, onClick: () => void setActive(v, false) }
                      : { label: t("Activate"), icon: Power, onClick: () => void setActive(v, true) }]} />
                  </RowActions>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {loading && !data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
      {editing && (
        <VenueDialog org={org} venue={editing === "new" ? null : editing}
                     onClose={() => setEditing(null)}
                     onSaved={() => { setEditing(null); reload(); }} />
      )}
    </SetupShell>
  );
}

function VenueDialog({ org, venue, onClose, onSaved }: {
  org: string; venue: Venue | null; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>(() => {
    if (!venue) return EMPTY;
    const { id: _id, organizer: _organizer, ...rest } = venue;
    return rest;
  });
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);
  const set = (patch: Partial<Form>) => setForm((f) => ({ ...f, ...patch }));
  const translated = (field: "name" | "directions" | "accessibility") => ({
    values: { de: form[`${field}_de`], en: form[`${field}_en`] },
    onChange: (lang: string, value: string) => set({ [`${field}_${lang}`]: value }),
  });
  const translatedError = (field: string) => {
    const text = [fieldError(fields, `${field}_de`, t), fieldError(fields, `${field}_en`, t)].filter(Boolean).join(" ");
    return text ? <span role="alert" className={errorClass}>{text}</span> : null;
  };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      if (venue) await patchVenue(venue.id, form);
      else await createVenue(org, form);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Dialog title={venue ? t("Edit venue") : t("New venue")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={FORM_FIELDS} />
        <div>
          <TranslatableField label={t("Name")} required labelClassName="text-sm font-medium text-slate-700 dark:text-slate-300"
                             hint={t("The German name is required.")} {...translated("name")} />
          {translatedError("name")}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Street and number")} error={fieldError(fields, "street", t)}>
            <TextInput required maxLength={200} value={form.street} onChange={(e) => set({ street: e.target.value })} />
          </Field>
          <Field label={t("Room")} error={fieldError(fields, "room", t)} hint={t("Optional, e.g. \"Room 15/E04\".")}>
            <TextInput maxLength={200} value={form.room} onChange={(e) => set({ room: e.target.value })} />
          </Field>
          <Field label={t("Postal code")} error={fieldError(fields, "postal_code", t)}>
            <TextInput required maxLength={20} value={form.postal_code} onChange={(e) => set({ postal_code: e.target.value })} />
          </Field>
          <Field label={t("City")} error={fieldError(fields, "city", t)}>
            <TextInput required maxLength={200} value={form.city} onChange={(e) => set({ city: e.target.value })} />
          </Field>
        </div>
        <Field label={t("Map link")} error={fieldError(fields, "map_url", t)} hint={t("Optional, e.g. a link to the campus map.")}>
          <TextInput type="url" value={form.map_url} placeholder="https://" onChange={(e) => set({ map_url: e.target.value })} />
        </Field>
        <div>
          <TranslatableField label={t("Directions")} multiline rows={3} labelClassName="text-sm font-medium text-slate-700 dark:text-slate-300"
                             hint={t("Optional: how to get there, entrance, parking.")} {...translated("directions")} />
          {translatedError("directions")}
        </div>
        <div>
          <TranslatableField label={t("Accessibility")} multiline rows={3} labelClassName="text-sm font-medium text-slate-700 dark:text-slate-300"
                             hint={t("Optional: step-free access, lift, accessible toilet, hearing loop.")} {...translated("accessibility")} />
          {translatedError("accessibility")}
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={form.is_active} onChange={(e) => set({ is_active: e.target.checked })} />
          {t("Active (can be chosen for new events)")}
        </label>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
