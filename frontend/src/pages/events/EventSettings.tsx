// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Einstellungen": e-mail confirmation, companions, waiting-list
 *  promotion, reminders, attendance confirmation, contact address, registration period. Saves only changed fields. */
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { patchEvent } from "../../api/manage";
import { Button, Card, ErrorNote, Field, TextInput } from "../../components/ui";
import { parseReminderDays, showsPromoteWarning } from "../../lib/attendance";
import { errorFields, fieldError } from "../../lib/errors";
import { SETTINGS_FIELDS, settingsForm, settingsPatch, type SettingsForm } from "../../lib/eventForms";
import { SavedNote, useEventContext } from "./EventEditor";

export function EventSettings() {
  const { t } = useTranslation();
  const { event, setEvent, readOnly } = useEventContext();
  const [initial, setInitial] = useState(() => settingsForm(event));
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const fields = errorFields(error);
  const patch = useMemo(() => settingsPatch(initial, form), [initial, form]);
  const remindersInvalid = parseReminderDays(form.reminder_days) === null;
  const dirty = Object.keys(patch).length > 0;
  const set = (p: Partial<SettingsForm>) => { setSaved(false); setForm((f) => ({ ...f, ...p })); };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!dirty || remindersInvalid) return;
    setSaving(true);
    try {
      const updated = await patchEvent(event.id, patch);
      setEvent(updated);
      const next = settingsForm(updated);
      setInitial(next);
      setForm(next);
      setError(null);
      setSaved(true);
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="max-w-3xl" onSubmit={save} noValidate>
      <fieldset disabled={readOnly} className="min-w-0 space-y-5">
        <ErrorNote error={error} shownFields={SETTINGS_FIELDS} />
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("Registration")}</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Registration opens")} error={fieldError(fields, "registration_opens_at", t)}
                   hint={t("Optional. Empty: as soon as the event is published.")}>
              <TextInput type="datetime-local" value={form.registration_opens_at}
                         onChange={(e) => set({ registration_opens_at: e.target.value })} />
            </Field>
            <Field label={t("Registration closes")} error={fieldError(fields, "registration_closes_at", t)}
                   hint={t("Optional. Empty: when the event starts.")}>
              <TextInput type="datetime-local" value={form.registration_closes_at}
                         onChange={(e) => set({ registration_closes_at: e.target.value })} />
            </Field>
          </div>
          <Field label={t("Companions per registration (max.)")} error={fieldError(fields, "max_companions", t)}
                 hint={t("0 = no companions. Companions take seats in the same quota.")}>
            <TextInput type="number" min={0} max={20} className="max-w-32" value={form.max_companions}
                       onChange={(e) => set({ max_companions: e.target.value })} />
          </Field>
        </Card>
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("E-mail confirmation")}</h2>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-0.5" checked={form.require_email_verification}
                   onChange={(e) => set({ require_email_verification: e.target.checked })} />
            <span>{t("Participants must confirm their e-mail address (double opt-in)")}</span>
          </label>
          {form.require_email_verification && (
            <Field label={t("Time to confirm (hours)")} error={fieldError(fields, "verification_hours", t)}
                   hint={t("Unconfirmed registrations hold a seat until then and expire afterwards (1–168 hours).")}>
              <TextInput type="number" min={1} max={168} className="max-w-32" value={form.verification_hours}
                         onChange={(e) => set({ verification_hours: e.target.value })} />
            </Field>
          )}
        </Card>
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("Waiting list")}</h2>
          <Field label={t("Promote automatically until … hours before the start")}
                 error={fieldError(fields, "promote_until_hours_before", t)}
                 hint={t("Empty: until the event starts. Afterwards only the team can offer seats.")}>
            <TextInput type="number" min={0} max={720} className="max-w-32" value={form.promote_until_hours_before}
                       onChange={(e) => set({ promote_until_hours_before: e.target.value })} />
          </Field>
        </Card>
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("Reminders")}</h2>
          <Field label={t("Days before the start")}
                 error={remindersInvalid
                   ? t("Please enter up to 3 different whole numbers between 1 and 60, separated by commas.")
                   : fieldError(fields, "reminder_days", t)}
                 hint={t("Days before start, comma-separated, max. 3")}>
            <TextInput inputMode="numeric" className="max-w-48" placeholder="7, 1" value={form.reminder_days}
                       onChange={(e) => set({ reminder_days: e.target.value })} />
          </Field>
        </Card>
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("Confirm attendance")}</h2>
          <label className="flex items-start gap-2 text-sm">
            <input type="checkbox" className="mt-0.5" checked={form.attendance_enabled}
                   onChange={(e) => set({ attendance_enabled: e.target.checked })} />
            <span>{t("Ask confirmed participants to confirm their attendance")}</span>
          </label>
          {form.attendance_enabled && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label={t("Request … days before the start")} error={fieldError(fields, "attendance_request_days", t)}
                       hint={t("1–60 days. The request is sent by e-mail.")}>
                  <TextInput type="number" min={1} max={60} className="max-w-32" value={form.attendance_request_days}
                             onChange={(e) => set({ attendance_request_days: e.target.value })} />
                </Field>
                <Field label={t("Deadline … days before the start")} error={fieldError(fields, "attendance_deadline_days", t)}
                       hint={t("1–59 days. Without a confirmation by then, the seat is released and the next person moves up.")}>
                  <TextInput type="number" min={1} max={59} className="max-w-32" value={form.attendance_deadline_days}
                             onChange={(e) => set({ attendance_deadline_days: e.target.value })} />
                </Field>
              </div>
              {showsPromoteWarning(form) && (
                <p role="note" className="text-sm text-amber-800 dark:text-amber-300">
                  {t("Places released after this deadline are no longer filled automatically from the waiting list.")}
                </p>
              )}
            </>
          )}
        </Card>
        <Card className="space-y-4">
          <h2 className="text-base font-semibold">{t("Contact")}</h2>
          <Field label={t("Contact address for questions")} error={fieldError(fields, "contact_email", t)}
                 hint={t("Optional. Empty: the organizer's contact address.")}>
            <TextInput type="email" value={form.contact_email} onChange={(e) => set({ contact_email: e.target.value })} />
          </Field>
        </Card>
        {!readOnly && (
          <div className="flex items-center justify-end gap-3">
            <SavedNote show={saved && !dirty} />
            <Button type="submit" variant="primary" disabled={!dirty || saving || remindersInvalid}>{t("Save")}</Button>
          </div>
        )}
      </fieldset>
    </form>
  );
}
