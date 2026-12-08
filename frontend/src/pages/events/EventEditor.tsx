// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event editor (`/veranstaltungen/:id/…`): header with status and lifecycle
 *  actions, lock banner, tabs as nested routes; the tabs get the event through
 *  the outlet context. The "Übersicht" tab (`EventOverview`) lives here too. */
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink, Outlet, useLocation, useOutletContext, useParams } from "react-router-dom";
import { TranslatableField } from "@basicbar/ui";
import { RichTextEditor } from "@basicbar/ui/rich-text-editor";
import { ApiError } from "../../api/client";
import { createQuota, getEvent, listQuotas, listVenues, patchEvent, patchQuota } from "../../api/manage";
import type { Event, Quota, Venue, Whoami } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { DaysEditor } from "../../components/DaysEditor";
import { FormPreviewButton } from "../../components/FormPreviewButton";
import { LifecycleActions } from "../../components/LifecycleActions";
import { NoPermission } from "../../components/RequireRole";
import {
  Badge, Button, Card, ErrorNote, Field, PageHeader, Select, TextArea, TextInput,
} from "../../components/ui";
import { capacityFieldError, capacityForm, capacityInput, capacityMode, sameCapacity, type CapacityForm } from "../../lib/capacity";
import { errorFields, errorText, fieldError } from "../../lib/errors";
import { OVERVIEW_FIELDS, overviewForm, overviewPatch, type OverviewForm } from "../../lib/eventForms";
import { eventDateLabel, eventStatusLabel, eventStatusTone, eventTitle, publishProblems } from "../../lib/events";
import { EVENT_SECTIONS, rememberTab, sectionOf, tabOf } from "../../lib/eventNav";
import { localized } from "../../lib/i18nFields";
import { confirmRemovedDays } from "../../lib/programDays";
import { daysParams, sameDays, validateDays } from "../../lib/schedule";
import { useApi } from "../../lib/useApi";
import { CapacityCard } from "./CapacityCard";
import { EmbedCode } from "./EmbedCode";
import { VenueDetails } from "./VenueDetails";
import { hasRole, useSession } from "../../session";

// RichTextEditor is imported statically, never via React.lazy/Suspense: tiptap's
// useEditor destroys the editor before the effects of a Suspense retry render run,
// and the package's sync effect then crashes in Editor.getHTML.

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

const sectionLink = (active: boolean) =>
  `whitespace-nowrap rounded-full px-3 py-1.5 sm:px-4 text-base font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 ${
    active
      ? "bg-brand-600 text-white dark:bg-brand-500 dark:text-slate-950"
      : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
  }`;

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
  const { pathname } = useLocation();
  const base = `/veranstaltungen/${id}`;
  const subpath = pathname.startsWith(`${base}/`) ? pathname.slice(base.length + 1) : "";
  const currentTab = tabOf(subpath);
  // Remember the tab on every change of the first path segment (sub-page IDs are dropped).
  useEffect(() => { rememberTab(id, currentTab); }, [id, currentTab]);

  if (error instanceof ApiError && (error.status === 404 || error.status === 403)) return <NoPermission />;
  if (error) return <ErrorNote error={error} />;
  if (!event || event.id !== id) return <p className="text-sm text-slate-500">{t("Loading…")}</p>;

  const isAdmin = hasRole(whoami, "orgAdmin", event.organizer.slug);
  const readOnly = (event.locked_by_admin && !isAdmin) || event.status === "cancelled";
  const section = EVENT_SECTIONS.find((x) => x.key === sectionOf(subpath)) ?? EVENT_SECTIONS[0];
  const tabHref = (path: string) => (path ? `${base}/${path}` : base);
  const context: EventContext = { event, setEvent, reload, readOnly, isAdmin };

  return (
    <>
      <PageHeader
        title={eventTitle(event, i18n.language)}
        intro={t("Set up the event, inform the participants and run it. Changes take effect when you save.")}
        actions={
          <LifecycleActions event={event} whoami={whoami} isAdmin={isAdmin}
                            readOnly={event.locked_by_admin && !isAdmin}
                            onChanged={setEvent} onError={setActionError} />
        }
      />
      <div className="-mt-4 mb-4 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-slate-600 dark:text-slate-300">
        <span className="text-base font-semibold text-slate-900 dark:text-slate-100">
          {eventDateLabel(event, i18n.language, t)}
        </span>
        <Badge tone={eventStatusTone(event.status)}>{eventStatusLabel(event.status, t)}</Badge>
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
      <nav aria-label={t("Areas")} className="mb-3 flex flex-wrap gap-1 sm:gap-2">
        {EVENT_SECTIONS.map((x) => {
          const active = x.key === section.key;
          return (
            <Link key={x.key} to={tabHref(x.tabs[0].path)} aria-current={active ? "page" : undefined}
                  className={sectionLink(active)}>
              {t(x.label)}
            </Link>
          );
        })}
      </nav>
      <nav aria-label={t(section.label)} className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200 dark:border-slate-800">
        {section.tabs.map((x) => (
          <NavLink key={x.path} end={x.path === ""} to={tabHref(x.path)} className={tab}>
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
  return localized(v.name_de, v.name_en, lang);
}

export function EventOverview() {
  const { t, i18n } = useTranslation();
  const { event, setEvent, reload: reloadEvent, readOnly } = useEventContext();
  const confirm = useConfirm();
  const [initial, setInitial] = useState(() => overviewForm(event));
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const venues = useApi(() => listVenues(event.organizer.slug), [event.organizer.slug]);
  const quotas = useApi(() => listQuotas(event.id), [event.id]);
  // After a save the fresh list replaces the loaded one at once, so mode, baseline and Save stay consistent.
  const [freshQuotas, setFreshQuotas] = useState<Quota[] | null>(null);
  const quotaList = freshQuotas ?? quotas.data;
  const mode = quotaList ? capacityMode(quotaList) : null;
  const simpleQuota = mode?.kind === "simple" ? mode.quota : null;
  const [capInitial, setCapInitial] = useState<CapacityForm>(() => capacityForm(null));
  const [cap, setCap] = useState<CapacityForm>(capInitial);
  const [capError, setCapError] = useState<unknown>(null);
  // Baseline and form of the card follow the loaded quotas (after loading and after each save).
  useEffect(() => {
    if (!quotaList) return;
    const m = capacityMode(quotaList);
    const next = capacityForm(m.kind === "simple" ? m.quota : null);
    setCapInitial(next);
    setCap(next);
  }, [quotaList]);
  const session = useSession();
  const limits = session.state === "user" ? session.whoami.schedule : null;
  const fields = errorFields(error);
  const capFields = errorFields(capError);
  const seatsCode = capacityFieldError(capError);
  const [eventPartSaved, setEventPartSaved] = useState(false);
  const patch = useMemo(() => overviewPatch(initial, form), [initial, form]);
  const capDirty = mode?.kind === "simple" && !sameCapacity(capInitial, cap);
  const dirty = Object.keys(patch).length > 0 || capDirty;
  // Server errors, else the same checks right away, but only for days the user changed.
  const clientDayCodes = !limits || sameDays(initial.days, form.days) ? [] : validateDays(form.days, limits);
  const daysError = !limits ? undefined : fieldError(fields, "days", t, daysParams(limits))
    ?? (clientDayCodes.length ? fieldError({ days: clientDayCodes }, "days", t, daysParams(limits)) : undefined);
  const set = (p: Partial<OverviewForm>) => { setSaved(false); setForm((f) => ({ ...f, ...p })); };
  const setCapacity = (p: Partial<CapacityForm>) => { setSaved(false); setCap((c) => ({ ...c, ...p })); };

  // Active venues, plus the event's current one even if it was deactivated since.
  const venueOptions = (venues.data ?? []).filter((v) => v.is_active || v.id === event.venue);
  const venuesUnavailable = !!venues.error;
  const chosenVenue = form.venue === null ? undefined : venues.data?.find((v) => v.id === form.venue);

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
    setSaved(false);
    setCapError(null);
    setEventPartSaved(false);
    let eventSaved = true;
    try {
      if (Object.keys(patch).length > 0) {
        eventSaved = false;
        // Removing (or moving) a day loses the placements on it: ask first, with fresh numbers.
        const go = !patch.days || await confirmRemovedDays(
          form.days,
          async () => (await getEvent(event.id)).placed_by_date,
          (count) => confirm({
            title: t("Remove days from the program?"),
            body: t("{{count}} items are scheduled on the removed days. They go back to \"Not scheduled yet\".", { count }),
            confirmLabel: t("Save"),
            destructive: true,
          }),
        );
        if (!go) { setSaving(false); return; }
        const updated = await patchEvent(event.id, patch);
        setEvent(updated);
        // Re-baseline from the server (it sanitises the description).
        const next = overviewForm(updated);
        setInitial(next);
        setForm(next);
        eventSaved = true;
      }
      setError(null);
    } catch (err) {
      setError(err);
      setSaving(false);
      return;
    }
    // The total seats are a quota of their own: the event part above stays saved if this fails.
    try {
      if (capDirty) {
        const input = capacityInput(cap, simpleQuota, t("General"));
        const savedQuota = !input ? null
          : simpleQuota ? await patchQuota(event.id, simpleQuota.id, input) : await createQuota(event.id, input);
        if (savedQuota) {
          // Simple mode has at most one quota: take the saved one as baseline at once (no second create
          // on a retry), then refresh the list best-effort.
          setFreshQuotas([savedQuota]);
          reloadEvent(); // the utilisation in the header
          try { setFreshQuotas(await listQuotas(event.id)); } catch { /* keep the saved quota */ }
        } else {
          setCapInitial(cap); // nothing to save (no seats given): just clear the changed marker
        }
      }
      setSaved(eventSaved);
    } catch (err) {
      setCapError(err);
      setEventPartSaved(eventSaved && Object.keys(patch).length > 0);
    } finally {
      setSaving(false);
    }
  }

  // Back to the last saved state (nothing was sent yet).
  function discard() {
    setForm(initial);
    setCap(capInitial);
    setError(null);
    setCapError(null);
    setEventPartSaved(false);
  }

  const published = event.status === "published" || event.status === "paused";
  // Read-only inputs instead of a disabled fieldset: the language tabs (buttons) stay usable.
  const readOnlyInput = ({ value, id }: { value: string; id: string }) => <TextInput id={id} value={value} readOnly />;
  const readOnlyText = ({ value, id }: { value: string; id: string }) => <TextArea id={id} rows={2} value={value} readOnly />;

  if (!limits) return null; // the editor is only reachable when signed in

  return (
    <form className="max-w-4xl space-y-5" onSubmit={save} noValidate>
      <ErrorNote error={error} shownFields={OVERVIEW_FIELDS} />
      <ErrorNote error={seatsCode ? null : capError} shownFields={OVERVIEW_FIELDS} />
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
              <RichTextEditor key={lang} id={id} labelledBy={labelId} value={value} onChange={onChange}
                              editable={!readOnly} />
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
        <DaysEditor label={t("Dates")} error={daysError}
                    hint={t("Each day has a date, a start time and a duration. Each day appears as its own calendar entry.")}
                    days={form.days} onChange={(days) => set({ days })} limits={limits}
                    disabled={readOnly} minDays={initial.days.length === 0 ? 0 : 1} />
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
                 hint={form.venue === null ? t("E.g. address and room.") : t("Optional, shown in addition to the venue details below, e.g. \"Foyer\".")}>
            <TextArea rows={3} maxLength={2000} value={form.location_text} disabled={readOnly}
                      onChange={(e) => set({ location_text: e.target.value })} />
          </Field>
        </div>
        {chosenVenue && <VenueDetails venue={chosenVenue} />}
        <Field label={t("Online link")} error={fieldError(fields, "online_url", t)}
               hint={t("Optional, e.g. a video conference link.")}>
          <TextInput type="url" placeholder="https://" value={form.online_url} disabled={readOnly}
                     onChange={(e) => set({ online_url: e.target.value })} />
        </Field>
      </Card>
      <CapacityCard quotas={quotaList} loadError={quotas.error} form={cap} onChange={setCapacity}
                    error={fieldError(capFields, "seats", t) ?? (seatsCode ? errorText(seatsCode, t) : undefined)} readOnly={readOnly || saving} eventId={event.id} />
      <div className="flex flex-wrap items-center justify-end gap-3">
        {!readOnly && eventPartSaved && capError != null && (
          <span role="status" className="text-sm text-emerald-700 dark:text-emerald-400">
            {t("The event details were saved, the seats were not.")}
          </span>
        )}
        {!readOnly && <SavedNote show={saved && !dirty} />}
        <FormPreviewButton eventId={event.id} />
        {!readOnly && (
          <>
            <Button onClick={discard} disabled={!dirty || saving}>{t("Cancel")}</Button>
            <Button type="submit" variant="primary" disabled={!dirty || saving}>{t("Save")}</Button>
          </>
        )}
      </div>
      <EmbedCode event={event} />
    </form>
  );
}
