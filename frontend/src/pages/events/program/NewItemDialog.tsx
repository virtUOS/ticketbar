// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Add break" and "New session": creates a team item and, if a day is chosen, places it right
 *  away with the version of the new item. A break needs a day and always belongs to the plenary. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { TranslatableField } from "@basicbar/ui";
import { createItem, getPlan, placeItem } from "../../../api/manage";
import type { ItemKind, Plan } from "../../../api/types";
import { Dialog } from "../../../components/Dialog";
import { Button, ErrorNote, Field, Select, TextInput } from "../../../components/ui";
import { errorFields, fieldError } from "../../../lib/errors";
import { localized } from "../../../lib/i18nFields";
import { timeOptions } from "../../../lib/planner";
import { errorClass, labelClass } from "../EventEditor";
import { PLENARY, dayOptionLabel } from "./PlaceDialog";

export function NewItemDialog({ eventId, kind, plan, onDone, onClose }: {
  eventId: number;
  kind: ItemKind;
  plan: Plan;
  /** The plan after creating (and placing) the item; `error` when only the placement failed. */
  onDone: (result: { plan?: Plan; error?: unknown }) => void;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const isBreak = kind === "break";
  const [form, setForm] = useState({ title_de: "", title_en: "", duration: isBreak ? "15" : "30" });
  const [date, setDate] = useState(isBreak ? (plan.days[0]?.date ?? "") : "");
  const [time, setTime] = useState("");
  const [room, setRoom] = useState(PLENARY);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  // Our own "required" message only after a submit attempt (the field itself already marks it).
  const [attempted, setAttempted] = useState(false);
  const fields = errorFields(error);

  const day = plan.days.find((d) => d.date === date);
  const times = day ? timeOptions(day, plan.snap_minutes) : [];
  const selectedTime = times.includes(time) ? time : (times[0] ?? "");
  const titleMissing = attempted && form.title_de.trim() === "";
  const titleError = titleMissing
    ? t("The German title is required.")
    : [fieldError(fields, "title_de", t), fieldError(fields, "title_en", t)].filter(Boolean).join(" ");

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (saving) return;
    setAttempted(true);
    if (form.title_de.trim() === "") return;
    setSaving(true);
    let created;
    try {
      created = await createItem(eventId, {
        kind, title_de: form.title_de, title_en: form.title_en, duration_minutes: form.duration,
      });
    } catch (err) {
      setError(err);
      setSaving(false);
      return;
    }
    // From here the item exists: never create it again, close and show what happened instead.
    try {
      const next = day && selectedTime
        ? await placeItem(eventId, created.id, {
          version: created.version, date, start_time: selectedTime,
          room: isBreak || room === PLENARY ? null : Number(room), plenary: isBreak || room === PLENARY,
        })
        : await getPlan(eventId);
      onDone({ plan: next });
    } catch (err) {
      let reloaded: Plan | undefined;
      try { reloaded = await getPlan(eventId); } catch { /* the page keeps its old plan */ }
      onDone({ plan: reloaded, error: err });
    }
    setSaving(false);
    onClose();
  }

  return (
    <Dialog title={isBreak ? t("Add break") : t("New session")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["title_de", "title_en", "duration_minutes"]} />
        <div>
          <TranslatableField label={t("Title")} required labelClassName={labelClass}
                             values={{ de: form.title_de, en: form.title_en }}
                             onChange={(l, value) => setForm((f) => ({ ...f, [`title_${l}`]: value }))} />
          {titleError && <span role="alert" className={errorClass}>{titleError}</span>}
        </div>
        <Field label={t("Duration (minutes)")} error={fieldError(fields, "duration_minutes", t)}>
          <TextInput type="number" min={1} max={600} value={form.duration} aria-label={t("Duration (minutes)")}
                     onChange={(e) => setForm((f) => ({ ...f, duration: e.target.value }))} />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Day")} hint={isBreak ? undefined : t("Optional. Without a day the session is listed under \"Not scheduled yet\".")}>
            <Select value={date} onChange={(e) => setDate(e.target.value)}>
              {!isBreak && <option value="">{t("Not scheduled yet")}</option>}
              {plan.days.map((d) => <option key={d.date} value={d.date}>{dayOptionLabel(d.date, lang)}</option>)}
            </Select>
          </Field>
          <Field label={t("Time of day")}>
            <Select value={selectedTime} disabled={!day} onChange={(e) => setTime(e.target.value)}>
              {times.map((x) => <option key={x} value={x}>{x}</option>)}
            </Select>
          </Field>
        </div>
        {!isBreak && (
          <Field label={t("Room")}>
            <Select value={room} disabled={!day} onChange={(e) => setRoom(e.target.value)}>
              <option value={PLENARY}>{t("Plenary (all rooms)")}</option>
              {plan.rooms.map((r) => <option key={r.id} value={r.id}>{localized(r.name_de, r.name_en, lang)}</option>)}
            </Select>
          </Field>
        )}
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving || (isBreak && !day)}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
