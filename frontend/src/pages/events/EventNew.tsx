// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Neue Veranstaltung": organizer, title, day, start and duration → creates a draft
 *  and opens the editor. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { createEvent } from "../../api/manage";
import type { OrganizerRef, ScheduleLimits } from "../../api/types";
import { NoPermission } from "../../components/RequireRole";
import { Button, Card, ErrorNote, Field, Narrow, PageHeader, Select, TextInput } from "../../components/ui";
import { DaysEditor } from "../../components/DaysEditor";
import { errorFields, fieldError } from "../../lib/errors";
import { daysParams, tomorrow, type DayForm } from "../../lib/schedule";
import { useSession } from "../../session";

const FORM_FIELDS = ["organizer", "title_de", "days"];

export function EventNew() {
  const session = useSession();
  if (session.state !== "user") return null;
  const organizers = session.whoami.creatable_organizers;
  if (organizers.length === 0) return <NoPermission />;
  return <NewEventForm organizers={organizers} limits={session.whoami.schedule} />;
}

function NewEventForm({ organizers, limits }: { organizers: OrganizerRef[]; limits: ScheduleLimits }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [organizer, setOrganizer] = useState(organizers.length === 1 ? organizers[0].slug : "");
  const [title, setTitle] = useState("");
  const [days, setDays] = useState<DayForm[]>(() => [{ date: tomorrow(), start_time: "10:00", duration_minutes: 120 }]);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      const created = await createEvent({
        organizer,
        title_de: title.trim(),
        days,
      });
      navigate(`/veranstaltungen/${created.id}`, { replace: true });
    } catch (err) {
      setError(err);
      setSaving(false);
    }
  }

  return (
    <Narrow className="max-w-2xl">
      <PageHeader
        title={t("New event")}
        intro={t("Start with the basics. The event is created as a draft; you add quotas, questions and details in the next step and publish it when it is ready.")}
      />
      <Card>
        <form className="space-y-4" onSubmit={save} noValidate>
          <ErrorNote error={error} shownFields={FORM_FIELDS} />
          <Field label={t("Organizer")} error={fieldError(fields, "organizer", t)}>
            <Select required value={organizer} onChange={(e) => setOrganizer(e.target.value)}>
              {organizers.length > 1 && <option value="">{t("Please choose")}</option>}
              {organizers.map((o) => <option key={o.slug} value={o.slug}>{o.name}</option>)}
            </Select>
          </Field>
          <Field label={t("Title (German)")} error={fieldError(fields, "title_de", t)}
                 hint={t("You can add the English title and the description afterwards.")}>
            <TextInput required maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} />
          </Field>
          <DaysEditor label={t("Date and time")} error={fieldError(fields, "days", t, daysParams(limits))}
                      hint={t("More days can be added once the event exists.")}
                      days={days} onChange={setDays} limits={limits} allowAdd={false} />
          <div className="flex justify-end gap-2">
            <Button onClick={() => navigate("/veranstaltungen")}>{t("Cancel")}</Button>
            <Button type="submit" variant="primary" disabled={saving || !organizer}>{t("Create draft")}</Button>
          </div>
        </form>
      </Card>
    </Narrow>
  );
}
