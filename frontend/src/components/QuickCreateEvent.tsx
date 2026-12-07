// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Slim "New event" panel below the list header: organizer (only with a choice) and
 *  German title create a draft with the date still open and open it in the editor.
 *  Escape and "Cancel" close the panel (the parent returns the focus). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { createEvent } from "../api/manage";
import type { OrganizerRef } from "../api/types";
import { errorFields, fieldError } from "../lib/errors";
import { Button, Card, ErrorNote, Field, Select, TextInput } from "./ui";

const FORM_FIELDS = ["organizer", "title_de"];

export function QuickCreateEvent({ organizers, onCancel }: { organizers: OrganizerRef[]; onCancel: () => void }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [organizer, setOrganizer] = useState(organizers.length === 1 ? organizers[0].slug : "");
  const [title, setTitle] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (saving || !organizer || !title.trim()) return;
    setSaving(true);
    try {
      const created = await createEvent({ organizer, title_de: title.trim() });
      navigate(`/veranstaltungen/${created.id}`);
    } catch (err) {
      setError(err);
      setSaving(false);
    }
  }

  return (
    <Card className="mb-4">
      <form className="space-y-4" onSubmit={save} noValidate aria-label={t("New event")}
            onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); onCancel(); } }}>
        <ErrorNote error={error} shownFields={organizers.length > 1 ? FORM_FIELDS : ["title_de"]} />
        <div className="flex flex-wrap items-end gap-3">
          {organizers.length > 1 && (
            <Field label={t("Organizer")} error={fieldError(fields, "organizer", t)}>
              <Select required value={organizer} onChange={(e) => setOrganizer(e.target.value)}>
                <option value="">{t("Please choose")}</option>
                {organizers.map((o) => <option key={o.slug} value={o.slug}>{o.name}</option>)}
              </Select>
            </Field>
          )}
          <div className="min-w-64 flex-1">
            <Field label={t("Title (German)")} error={fieldError(fields, "title_de", t)}>
              <TextInput required autoFocus maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
            </Field>
          </div>
        </div>
        {organizers.length === 1 && (
          <p className="text-sm text-slate-600 dark:text-slate-300">{organizers[0].name}</p>
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onCancel}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving || !organizer || !title.trim()}>{t("Create")}</Button>
        </div>
      </form>
    </Card>
  );
}
