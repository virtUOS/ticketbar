// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event editor (`/veranstaltungen/:id/…`): header with status and lifecycle
 *  actions, lock banner, tabs as nested routes; the tabs get the event through
 *  the outlet context. The "Übersicht" tab (`EventOverview`) lives here too. */
import { Suspense, lazy, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { NavLink, Outlet, useOutletContext, useParams } from "react-router-dom";
import { TranslatableField } from "@basicbar/ui";
import { ApiError } from "../../api/client";
import { getEvent, listVenues, patchEvent } from "../../api/manage";
import type { Event, Venue, Whoami } from "../../api/types";
import { LifecycleActions } from "../../components/LifecycleActions";
import { NoPermission } from "../../components/RequireRole";
import {
  Badge, Button, Card, EmptyState, ErrorNote, Field, PageHeader, Select, TextArea, TextInput,
} from "../../components/ui";
import { errorFields, fieldError } from "../../lib/errors";
import { formatDateRange } from "../../lib/format";
import { OVERVIEW_FIELDS, overviewForm, overviewPatch, type OverviewForm } from "../../lib/eventForms";
import { eventStatusLabel, eventStatusTone, eventTitle, publishProblems } from "../../lib/events";
import { useApi } from "../../lib/useApi";
import { hasRole, useSession } from "../../session";

// TipTap is large: load the editor only when the overview tab renders it (own chunk).
const RichTextEditor = lazy(() =>
  import("@basicbar/ui/rich-text-editor").then((m) => ({ default: m.RichTextEditor })));

export interface EventContext {
  event: Event;
  /** Replace the event after a write that returned it. */
  setEvent: (event: Event) => void;
  /** Load the event again (e.g. after quota changes, for the usage numbers). */
  reload: () => void;
  /** Locked by admins (and the user is none) or cancelled: no writes. */
  readOnly: boolean;
  isAdmin: boolean;
}

export const useEventContext = () => useOutletContext<EventContext>();

// t("Overview") t("Participants") t("Quotas & codes") t("Questions") t("Team") t("Settings")
const TABS = [
  { path: "", label: "Overview" },
  { path: "teilnehmende", label: "Participants" },
  { path: "kontingente", label: "Quotas & codes" },
  { path: "fragen", label: "Questions" },
  { path: "team", label: "Team" },
  { path: "einstellungen", label: "Settings" },
] as const;

const tab = ({ isActive }: { isActive: boolean }) =>
  `-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 ${
    isActive
      ? "border-brand-500 text-slate-900 dark:text-slate-100"
      : "border-transparent text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
  }`;

export const labelClass = "text-sm font-medium text-slate-700 dark:text-slate-300";
export const errorClass = "mt-1 block text-xs text-red-700 dark:text-red-400";

export function EventEditor() {
  const session = useSession();
  if (session.state !== "user") return null;
  return <EventEditorFor whoami={session.whoami} />;
}

function EventEditorFor({ whoami }: { whoami: Whoami }) {
  const { t, i18n } = useTranslation();
  const id = Number(useParams().id);
  const { data, error, reload } = useApi(() => getEvent(id), [id]);
  const [event, setEvent] = useState<Event | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  useEffect(() => { setEvent(data); }, [data]);
  useEffect(() => { setActionError(null); }, [id]);

  if (error instanceof ApiError && (error.status === 404 || error.status === 403)) return <NoPermission />;
  if (error) return <ErrorNote error={error} />;
  if (!event || event.id !== id) return <p className="text-sm text-slate-500">{t("Loading…")}</p>;

  const isAdmin = hasRole(whoami, "orgAdmin", event.organizer.slug);
  const readOnly = (event.locked_by_admin && !isAdmin) || event.status === "cancelled";
  const base = `/veranstaltungen/${event.id}`;
  const context: EventContext = { event, setEvent, reload, readOnly, isAdmin };

  return (
    <>
      <PageHeader
        title={eventTitle(event, i18n.language)}
        intro={t("Edit the event's content, quotas, questions and settings here. Changes take effect when you save.")}
        actions={
          <LifecycleActions event={event} whoami={whoami} isAdmin={isAdmin}
                            readOnly={event.locked_by_admin && !isAdmin}
                            onChanged={setEvent} onError={setActionError} />
        }
      />
      <div className="-mt-4 mb-4 flex flex-wrap items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
        <Badge tone={eventStatusTone(event.status)}>{eventStatusLabel(event.status, t)}</Badge>
        <span>{formatDateRange(event.starts_at, event.ends_at, i18n.language)}</span>
        <span aria-hidden>·</span>
        <span>{event.organizer.name}</span>
      </div>
      {event.locked_by_admin && (
        <p role="status" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">
          <strong>{t("Locked by admins.")}</strong>{" "}
          {isAdmin
            ? t("Registration is stopped and the team cannot change the event until you unlock it.")
            : t("Registration is stopped and the event cannot be changed. Please contact the organizer's admins.")}
        </p>
      )}
      {event.status === "cancelled" && (
        <p role="status" className="mb-4 rounded-lg bg-slate-100 p-3 text-sm dark:bg-slate-900">
          {t("The event has been cancelled and can no longer be changed. You can copy it as a template.")}
        </p>
      )}
      <LifecycleError error={actionError} />
      <nav aria-label={t("Event")} className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200 dark:border-slate-800">
        {TABS.map((x) => (
          <NavLink key={x.path} end={x.path === ""} to={x.path ? `${base}/${x.path}` : base} className={tab}>
            {t(x.label)}
          </NavLink>
        ))}
      </nav>
      <div key={event.id}>
        <Outlet context={context} />
      </div>
    </>
  );
}

/** Errors of the header actions; `not_publishable` lists what is missing. */
function LifecycleError({ error }: { error: unknown }) {
  const { t } = useTranslation();
  if (!error) return null;
  if (error instanceof ApiError && error.code === "not_publishable") {
    const items = publishProblems(error.fields, t);
    return (
      <div role="alert" className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">
        <p className="font-medium">{t("The event cannot be published yet. Missing:")}</p>
        <ul className="mt-1 list-disc pl-5">
          {items.map((text) => <li key={text}>{text}</li>)}
        </ul>
      </div>
    );
  }
  return <div className="mb-4"><ErrorNote error={error} /></div>;
}

/** Placeholder for tabs built in the next step. */
export function EventTabComingSoon() {
  const { t } = useTranslation();
  return <EmptyState>{t("This tab follows in the next step.")}</EmptyState>;
}

/** Inline "Saved." note next to a save button. */
export function SavedNote({ show }: { show: boolean }) {
  const { t } = useTranslation();
  return (
    <span role="status" className="text-sm text-emerald-700 dark:text-emerald-400">
      {show ? t("Saved.") : ""}
    </span>
  );
}

// --- Übersicht ----------------------------------------------------------------------

function venueName(v: Venue, lang: string) {
  return (lang.startsWith("en") && v.name_en) || v.name_de;
}

export function EventOverview() {
  const { t, i18n } = useTranslation();
  const { event, setEvent, readOnly } = useEventContext();
  const [initial, setInitial] = useState(() => overviewForm(event));
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const venues = useApi(() => listVenues(event.organizer.slug), [event.organizer.slug]);
  const fields = errorFields(error);
  const patch = useMemo(() => overviewPatch(initial, form), [initial, form]);
  const dirty = Object.keys(patch).length > 0;
  const set = (p: Partial<OverviewForm>) => { setSaved(false); setForm((f) => ({ ...f, ...p })); };

  // Active venues, plus the event's current one even if it was deactivated since.
  const venueOptions = (venues.data ?? []).filter((v) => v.is_active || v.id === event.venue);
  const venuesUnavailable = !!venues.error;

  const translated = (field: "title" | "summary" | "description") => ({
    values: { de: form[`${field}_de`], en: form[`${field}_en`] },
    onChange: (lang: string, value: string) => set({ [`${field}_${lang}`]: value } as Partial<OverviewForm>),
  });
  const translatedError = (field: string) => {
    const text = [fieldError(fields, `${field}_de`, t), fieldError(fields, `${field}_en`, t)].filter(Boolean).join(" ");
    return text ? <span role="alert" className={errorClass}>{text}</span> : null;
  };

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (!dirty) return;
    setSaving(true);
    try {
      const updated = await patchEvent(event.id, patch);
      setEvent(updated);
      // Re-baseline from the server (it sanitises the description).
      const next = overviewForm(updated);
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

  const published = event.status === "published" || event.status === "paused";
  // Read-only inputs instead of a disabled fieldset: the language tabs (buttons) stay usable.
  const readOnlyInput = ({ value, id }: { value: string; id: string }) => <TextInput id={id} value={value} readOnly />;
  const readOnlyText = ({ value, id }: { value: string; id: string }) => <TextArea id={id} rows={2} value={value} readOnly />;

  return (
    <form className="max-w-4xl space-y-5" onSubmit={save} noValidate>
      <ErrorNote error={error} shownFields={OVERVIEW_FIELDS} />
      <Card className="space-y-4">
        <div>
          <TranslatableField label={t("Title")} required labelClassName={labelClass}
                             hint={t("The German title is required.")} {...translated("title")}
                             renderInput={readOnly ? readOnlyInput : undefined} />
          {translatedError("title")}
        </div>
        <div>
          <TranslatableField label={t("Summary")} multiline rows={2} labelClassName={labelClass}
                             hint={t("One or two sentences for the event list.")} {...translated("summary")}
                             renderInput={readOnly ? readOnlyText : undefined} />
          {translatedError("summary")}
        </div>
        <div>
          <TranslatableField
            label={t("Description")} labelClassName={labelClass} format="html" {...translated("description")}
            renderInput={({ value, onChange, id, lang, labelId }) => (
              <Suspense fallback={<p className="text-sm text-slate-500">{t("Loading…")}</p>}>
                <RichTextEditor key={lang} id={id} labelledBy={labelId} value={value} onChange={onChange}
                                editable={!readOnly} />
              </Suspense>
            )}
          />
          {translatedError("description")}
        </div>
      </Card>
      <Card className="space-y-4">
        <h2 className="text-base font-semibold">{t("Time and place")}</h2>
        {published && (
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {t("If you change the time or place, confirmed and provisional participants receive an e-mail with an updated calendar entry.")}
          </p>
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Start")} error={fieldError(fields, "starts_at", t)}>
            <TextInput type="datetime-local" required value={form.starts_at} disabled={readOnly}
                       onChange={(e) => set({ starts_at: e.target.value })} />
          </Field>
          <Field label={t("End")} error={fieldError(fields, "ends_at", t)}>
            <TextInput type="datetime-local" required value={form.ends_at} disabled={readOnly}
                       onChange={(e) => set({ ends_at: e.target.value })} />
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Venue")} error={fieldError(fields, "venue", t)}
                 hint={venuesUnavailable ? t("The venues of the organizer are not available to you; please describe the place as free text.") : t("Venues are maintained under Setup → Venues.")}>
            <Select value={form.venue ?? ""} disabled={readOnly || venuesUnavailable}
                    onChange={(e) => set({ venue: e.target.value ? Number(e.target.value) : null })}>
              <option value="">{t("No venue (free text)")}</option>
              {form.venue !== null && !venueOptions.some((v) => v.id === form.venue) && (
                <option value={form.venue}>{t("Current venue")}</option>
              )}
              {venueOptions.map((v) => (
                <option key={v.id} value={v.id}>
                  {venueName(v, i18n.language)}{v.is_active ? "" : ` (${t("inactive")})`}
                </option>
              ))}
            </Select>
          </Field>
          <Field label={form.venue === null ? t("Place (free text)") : t("Additional place details")}
                 error={fieldError(fields, "location_text", t)}
                 hint={form.venue === null ? t("E.g. address and room.") : t("Optional, e.g. \"Foyer\".")}>
            <TextInput maxLength={300} value={form.location_text} disabled={readOnly}
                       onChange={(e) => set({ location_text: e.target.value })} />
          </Field>
        </div>
        <Field label={t("Online link")} error={fieldError(fields, "online_url", t)}
               hint={t("Optional, e.g. a video conference link.")}>
          <TextInput type="url" placeholder="https://" value={form.online_url} disabled={readOnly}
                     onChange={(e) => set({ online_url: e.target.value })} />
        </Field>
      </Card>
      {!readOnly && (
        <div className="flex items-center justify-end gap-3">
          <SavedNote show={saved && !dirty} />
          <Button type="submit" variant="primary" disabled={!dirty || saving}>{t("Save")}</Button>
        </div>
      )}
    </form>
  );
}
