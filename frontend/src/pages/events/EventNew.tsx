// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Neue Veranstaltung": organizer, title, start and end → creates a draft
 *  and opens the editor. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { createEvent } from "../../api/manage";
import type { OrganizerRef } from "../../api/types";
import { NoPermission } from "../../components/RequireRole";
import { Button, Card, ErrorNote, Field, Narrow, PageHeader, Select, TextInput } from "../../components/ui";
import { fromLocalInput } from "../../lib/datetime";
import { errorFields, fieldError } from "../../lib/errors";
import { useSession } from "../../session";

const FORM_FIELDS = ["organizer", "title_de", "starts_at", "ends_at"];

export function EventNew() {
  const session = useSession();
  if (session.state !== "user") return null;
  const organizers = session.whoami.creatable_organizers;
  if (organizers.length === 0) return <NoPermission />;
  return <NewEventForm organizers={organizers} />;
}

function NewEventForm({ organizers }: { organizers: OrganizerRef[] }) {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [organizer, setOrganizer] = useState(organizers.length === 1 ? organizers[0].slug : "");
  const [title, setTitle] = useState("");
  const [startsAt, setStartsAt] = useState("");
  const [endsAt, setEndsAt] = useState("");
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
        starts_at: fromLocalInput(startsAt) ?? "",
        ends_at: fromLocalInput(endsAt) ?? "",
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
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Start")} error={fieldError(fields, "starts_at", t)}>
              <TextInput type="datetime-local" required value={startsAt}
                         onChange={(e) => setStartsAt(e.target.value)} />
            </Field>
            <Field label={t("End")} error={fieldError(fields, "ends_at", t)}>
              <TextInput type="datetime-local" required value={endsAt} onChange={(e) => setEndsAt(e.target.value)} />
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button onClick={() => navigate("/veranstaltungen")}>{t("Cancel")}</Button>
            <Button type="submit" variant="primary" disabled={saving || !organizer}>{t("Create draft")}</Button>
          </div>
        </form>
      </Card>
    </Narrow>
  );
}
