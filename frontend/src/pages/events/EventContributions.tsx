// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Beiträge": submitted contributions and team sessions (filter, decide, notify, export)
 *  and the tracks of the program (colour, order). Decisions only reach people on "Notify decisions". */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowUp, Download, Plus, Trash2 } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
import {
  createItem, createTrack, decideItem, deleteItem, deleteTrack, exportItems, listItems, listTracks,
  notifyDecisions, orderTracks, patchItem, patchTrack,
} from "../../api/manage";
import type {
  ItemDecision, ItemFilter, ItemInput, ItemKind, ItemStatus, ManagedItem, Track,
} from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Dialog } from "../../components/Dialog";
import { RowActions } from "../../components/RowActions";
import {
  AddLabel, Badge, Button, Card, EmptyState, ErrorNote, Field, PageHeader, Select, Table, TextArea, TextInput,
} from "../../components/ui";
import {
  TRACK_COLORS, TRACK_SWATCH, contributorsPayload, formatContributors, itemPatch, statusLabelKey, type ContributorRow, type TrackColor,
} from "../../lib/contributions";
import { errorFields, fieldError } from "../../lib/errors";
import { formatDateTime } from "../../lib/format";
import { localized } from "../../lib/i18nFields";
import { moveId } from "../../lib/pages";
import { exportFilename } from "../../lib/participants";
import { saveBlob } from "../../lib/saveFile";
import { statusLabel } from "../../lib/status";
import { useApi } from "../../lib/useApi";
import { errorClass, labelClass, SavedNote, useEventContext } from "./EventEditor";

const STATUS_TONE: Record<ItemStatus, "neutral" | "brand" | "ok" | "warn" | "danger" | "muted"> = {
  submitted: "warn", accepted: "ok", rejected: "danger", withdrawn: "muted",
};
const STATUSES: ItemStatus[] = ["submitted", "accepted", "rejected", "withdrawn"];

// t("Red") t("Blue") t("Green") t("Amber") t("Violet") t("Teal") t("Grey") t("Pink")
export const COLOR_NAMES: Record<TrackColor, string> = {
  red: "Red", blue: "Blue", green: "Green", amber: "Amber", violet: "Violet", teal: "Teal", slate: "Grey", pink: "Pink",
};

const itemTitle = (i: Pick<ManagedItem, "title_de" | "title_en">, lang: string) => localized(i.title_de, i.title_en, lang);
const trackName = (tr: Pick<Track, "name_de" | "name_en">, lang: string) => localized(tr.name_de, tr.name_en, lang);

function StatusBadge({ status }: { status: ItemStatus }) {
  const { t } = useTranslation();
  // t("Submitted") t("Accepted") t("Not accepted") t("Withdrawn")
  return <Badge tone={STATUS_TONE[status]}>{t(statusLabelKey(status))}</Badge>;
}

export function TrackDot({ color }: { color: string }) {
  return <span aria-hidden className={`inline-block h-3 w-3 shrink-0 rounded-full ${TRACK_SWATCH[color as TrackColor] ?? "bg-slate-400"}`} />;
}

export function EventContributions() {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const { event, readOnly } = useEventContext();
  const [filter, setFilter] = useState<ItemFilter>({});
  const items = useApi(() => listItems(event.id, filter), [event.id, filter.status, filter.track, filter.kind]);
  const tracks = useApi(() => listTracks(event.id), [event.id]);
  const [openItem, setOpenItem] = useState<ManagedItem | "session" | null>(null);
  const [notifying, setNotifying] = useState(false);
  const [actionError, setActionError] = useState<unknown>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const lang = i18n.language;
  const trackList = tracks.data ?? [];
  const trackById = new Map(trackList.map((tr) => [tr.id, tr]));
  const pending = items.data?.pending_notifications ?? 0;

  const refresh = () => { items.reload(); tracks.reload(); };

  async function exportCsv() {
    setBusy(true);
    try {
      const { blob, disposition } = await exportItems(event.id, lang.toLowerCase().startsWith("en") ? "en" : "de");
      saveBlob(blob, exportFilename(disposition, `${event.slug}-beitraege`, "csv"));
      setActionError(null);
    } catch (err) {
      setActionError(err);
    } finally {
      setBusy(false);
    }
  }

  async function remove(item: ManagedItem) {
    const ok = await confirm({
      title: t("Delete \"{{title}}\"?", { title: itemTitle(item, lang) }),
      body: t("The entry disappears from the program and cannot be restored."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteItem(event.id, item.id);
      setActionError(null);
      items.reload();
    } catch (err) {
      setActionError(err);
    }
  }

  const filtered = Boolean(filter.status || filter.track);
  const open = (item: ManagedItem) => { setActionError(null); setOpenItem(item); };

  return (
    <div>
      <PageHeader
        title={t("Contributions")}
        intro={t("Submitted contributions and your own sessions. Decisions are only communicated when you choose \"Notify decisions\".")}
        actions={(
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void exportCsv()} disabled={busy}>
              <span className="inline-flex items-center gap-1"><Download aria-hidden className="h-4 w-4" />{t("Export (CSV)")}</span>
            </Button>
            {!readOnly && pending > 0 && (
              <Button onClick={() => { setActionError(null); setInfo(null); setNotifying(true); }}>
                {t("Notify decisions ({{count}})", { count: pending })}
              </Button>
            )}
            {!readOnly && (
              <Button variant="primary" onClick={() => { setActionError(null); setOpenItem("session"); }}>
                <AddLabel>{t("New session")}</AddLabel>
              </Button>
            )}
          </div>
        )}
      />
      <div className="space-y-6">
        <ErrorNote error={items.error ?? tracks.error ?? actionError} />
        {info && <p role="status" className="text-sm text-emerald-700 dark:text-emerald-400">{info}</p>}
        <section className="space-y-3" aria-labelledby="items-heading">
          <h2 id="items-heading" className="sr-only">{t("Contributions")}</h2>
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-sm">
              <span className={labelClass}>{t("Status")}</span>
              <Select value={filter.status ?? ""}
                      onChange={(e) => setFilter((f) => ({ ...f, status: (e.target.value || undefined) as ItemStatus | undefined }))}>
                <option value="">{t("All")}</option>
                {STATUSES.map((s) => <option key={s} value={s}>{t(statusLabelKey(s))}</option>)}
              </Select>
            </label>
            <label className="text-sm">
              <span className={labelClass}>{t("Track")}</span>
              <Select value={filter.track ?? ""}
                      onChange={(e) => setFilter((f) => ({ ...f, track: e.target.value ? Number(e.target.value) : undefined }))}>
                <option value="">{t("All")}</option>
                {trackList.map((tr) => <option key={tr.id} value={tr.id}>{trackName(tr, lang)}</option>)}
              </Select>
            </label>
          </div>
          {items.data && items.data.items.length === 0 && (
            <EmptyState>{filtered ? t("No contributions match the filter.") : t("There are no contributions yet.")}</EmptyState>
          )}
          {items.data && items.data.items.length > 0 && (
            <Card>
              <Table head={[t("Title"), t("Contributors"), t("Track"), t("Duration"), t("Status"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
                {items.data.items.map((item) => {
                  const track = item.track === null ? undefined : trackById.get(item.track);
                  return (
                    <tr key={item.id} className="cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-900/50" onClick={() => open(item)}>
                      <td className="px-3 py-2">
                        <button type="button" className="text-left font-medium hover:underline"
                                onClick={(e) => { e.stopPropagation(); open(item); }}>
                          {itemTitle(item, lang) || t("(untitled)")}
                        </button>
                        {item.kind === "break" && <div className="text-xs text-slate-500">{t("Break")}</div>}
                        {item.kind === "session" && item.submitted_by === null && <div className="text-xs text-slate-500">{t("Created by the team")}</div>}
                      </td>
                      <td className="px-3 py-2 text-sm">{formatContributors(item.contributors)}</td>
                      <td className="px-3 py-2 text-sm">
                        {track && <span className="inline-flex items-center gap-1.5"><TrackDot color={track.color} />{trackName(track, lang)}</span>}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-sm">{t("{{minutes}} min", { minutes: item.duration_minutes })}</td>
                      <td className="px-3 py-2"><StatusBadge status={item.status} /></td>
                      <td className="px-3 py-2">
                        {!readOnly && item.submitted_by === null && (
                          <div className="flex justify-end" onClick={(e) => e.stopPropagation()}>
                            <RowActions onEdit={() => open(item)} onDelete={() => void remove(item)} />
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </Table>
            </Card>
          )}
          {items.loading && !items.data && <p className="text-sm text-slate-500">{t("Loading…")}</p>}
        </section>
        <TrackSection eventId={event.id} tracks={trackList} readOnly={readOnly} onChanged={refresh} />
      </div>
      {openItem && (
        <ItemDialog eventId={event.id} readOnly={readOnly} tracks={trackList}
                    item={typeof openItem === "string" ? null : openItem}
                    onClose={() => setOpenItem(null)}
                    onChanged={() => items.reload()}
                    onSaved={() => { setOpenItem(null); items.reload(); }} />
      )}
      {notifying && (
        <NotifyDialog eventId={event.id} count={pending} onClose={() => setNotifying(false)}
                      onSent={(sent) => {
                        setNotifying(false);
                        setInfo(t("{{count}} decisions were communicated.", { count: sent }));
                        items.reload();
                      }} />
      )}
    </div>
  );
}

// --- Item dialog -----------------------------------------------------------------------

interface ItemForm {
  title_de: string; title_en: string;
  abstract_de: string; abstract_en: string;
  duration_minutes: string;
  track: string;
  internal_note: string;
  contributors: ContributorRow[];
}

const defaultMinutes = (kind: ItemKind) => (kind === "break" ? 30 : 45);

function itemForm(item: ManagedItem | null): ItemForm {
  return {
    title_de: item?.title_de ?? "", title_en: item?.title_en ?? "",
    abstract_de: item?.abstract_de ?? "", abstract_en: item?.abstract_en ?? "",
    duration_minutes: String(item?.duration_minutes ?? defaultMinutes("session")),
    track: item?.track == null ? "" : String(item.track),
    internal_note: item?.internal_note ?? "",
    contributors: (item?.contributors ?? []).map((c) => ({ key: c.id, name: c.name, affiliation: c.affiliation, registration: c.registration })),
  };
}

/** API input of the form. A blank or invalid duration is left out on create (the API reports it as
 *  missing) and sent as text on an edit (where a missing key would just be ignored). */
function itemInput(form: ItemForm, { withContributors, edit }: { withContributors: boolean; edit: boolean }): ItemInput {
  const minutes = Number(form.duration_minutes);
  const validMinutes = form.duration_minutes.trim() !== "" && Number.isFinite(minutes);
  const input: ItemInput = {
    title_de: form.title_de, title_en: form.title_en,
    abstract_de: form.abstract_de, abstract_en: form.abstract_en,
    duration_minutes: validMinutes ? minutes : edit ? form.duration_minutes : undefined,
    track: form.track === "" ? null : Number(form.track),
    internal_note: form.internal_note,
  };
  if (withContributors) input.contributors = contributorsPayload(form.contributors);
  return input;
}

const ITEM_FIELDS = ["kind", "title_de", "title_en", "abstract_de", "abstract_en", "duration_minutes", "track", "internal_note", "contributors"] as const;

/** Detail of a submission (with decision buttons) or editor of a team session or break; `item` null creates one. */
function ItemDialog({ eventId, item, tracks, readOnly, onClose, onChanged, onSaved }: {
  eventId: number; item: ManagedItem | null; tracks: Track[]; readOnly: boolean;
  onClose: () => void; onChanged: () => void; onSaved: () => void;
}) {
  const { t, i18n } = useTranslation();
  const [current, setCurrent] = useState(item);
  const [initialForm] = useState<ItemForm>(() => itemForm(item));
  const [form, setForm] = useState<ItemForm>(initialForm);
  const [type, setType] = useState<ItemKind>("session");
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const [decided, setDecided] = useState(false);
  const fields = errorFields(error);
  const set = (p: Partial<ItemForm>) => setForm((f) => ({ ...f, ...p }));
  const submission = current?.submitted_by ?? null;
  const isBreak = (current?.kind ?? type) === "break";
  const notified = current?.decision_notified_at != null;
  const translated = (field: "title" | "abstract") => ({
    values: { de: form[`${field}_de`], en: form[`${field}_en`] },
    onChange: (l: string, value: string) => set({ [`${field}_${l}`]: value } as Partial<ItemForm>),
  });
  const translatedError = (field: string) => {
    const text = [fieldError(fields, `${field}_de`, t), fieldError(fields, `${field}_en`, t)].filter(Boolean).join(" ");
    return text ? <span role="alert" className={errorClass}>{text}</span> : null;
  };
  const setContributor = (i: number, p: Partial<ContributorRow>) =>
    set({ contributors: form.contributors.map((x, j) => (j === i ? { ...x, ...p } : x)) });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (readOnly || saving) return;
    const options = { withContributors: !isBreak, edit: current !== null };
    const input = itemInput(form, options);
    setSaving(true);
    try {
      // An edit sends only what changed, so it never resends a stale value.
      if (current) await patchItem(eventId, current.id, itemPatch(itemInput(initialForm, options), input));
      else await createItem(eventId, { ...input, kind: type });
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  async function decide(decision: ItemDecision) {
    if (!current || saving) return;
    setSaving(true);
    try {
      setCurrent(await decideItem(eventId, current.id, decision));
      setDecided(true);
      setError(null);
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  const title = current
    ? (itemTitle(current, i18n.language) || t("Contribution"))
    : (type === "break" ? t("New break") : t("New session"));
  const decisionLocked = readOnly || saving || notified || current?.status === "withdrawn";

  return (
    <Dialog title={title} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={ITEM_FIELDS} />
        {current && submission && (
          <div className="space-y-3 rounded-md border border-slate-200 p-3 text-sm dark:border-slate-700">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={current.status} />
              <span>
                {t("Submitted by")} {submission.name} ({submission.email}), {t("registration")}: {statusLabel(submission.status, false, t)}
              </span>
            </div>
            {current.consent_at && (
              <div className="text-xs text-slate-500">
                {t("Consent given on {{date}}", { date: formatDateTime(current.consent_at, i18n.language) })}
              </div>
            )}
            <div className="flex flex-wrap items-center gap-2">
              <Button disabled={decisionLocked || current.status === "accepted"} onClick={() => void decide("accepted")}>{t("Accept")}</Button>
              <Button disabled={decisionLocked || current.status === "rejected"} onClick={() => void decide("rejected")}>{t("Reject")}</Button>
              <Button disabled={decisionLocked || current.status === "submitted"} onClick={() => void decide("submitted")}>{t("Reset")}</Button>
              <SavedNote show={decided} />
            </div>
            {notified && (
              <p role="note" className="text-amber-800 dark:text-amber-300">
                {t("The decision has already been communicated and can no longer be changed.")}
              </p>
            )}
          </div>
        )}
        {!current && (
          <Field label={t("Type")}>
            <Select value={type} onChange={(e) => {
              const k = e.target.value as ItemKind;
              setType(k);
              set({ duration_minutes: String(defaultMinutes(k)) });
            }}>
              <option value="session">{t("Session")}</option>
              <option value="break">{t("Break")}</option>
            </Select>
          </Field>
        )}
        <fieldset disabled={readOnly} className="min-w-0 space-y-4">
          <div>
            <TranslatableField label={t("Title")} required labelClassName={labelClass}
                               hint={t("The German title is required.")} {...translated("title")} />
            {translatedError("title")}
          </div>
          {!isBreak && (
            <div>
              <TranslatableField label={t("Abstract")} multiline rows={5} labelClassName={labelClass} {...translated("abstract")} />
              {translatedError("abstract")}
            </div>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Duration (minutes)")} error={fieldError(fields, "duration_minutes", t)}>
              <TextInput type="number" min={1} max={600} value={form.duration_minutes} aria-label={t("Duration (minutes)")}
                         onChange={(e) => set({ duration_minutes: e.target.value })} />
            </Field>
            <Field label={t("Track")} error={fieldError(fields, "track", t)}>
              <Select value={form.track} onChange={(e) => set({ track: e.target.value })}>
                <option value="">{t("No track")}</option>
                {tracks.map((tr) => <option key={tr.id} value={tr.id}>{trackName(tr, i18n.language)}</option>)}
              </Select>
            </Field>
          </div>
          {!isBreak && (
            <fieldset className="space-y-2">
              <legend className={labelClass}>{t("Contributors")}</legend>
              {form.contributors.map((c, i) => (
                <div key={c.key} className="flex flex-wrap items-center gap-2">
                  <TextInput className="min-w-40 flex-1" aria-label={t("Name")} placeholder={t("Name")} maxLength={200}
                             value={c.name} onChange={(e) => setContributor(i, { name: e.target.value })} />
                  <TextInput className="min-w-40 flex-1" aria-label={t("Affiliation")} placeholder={t("Affiliation")} maxLength={200}
                             value={c.affiliation} onChange={(e) => setContributor(i, { affiliation: e.target.value })} />
                  <button type="button" title={t("Remove")} aria-label={t("Remove {{name}}", { name: c.name || String(i + 1) })}
                          onClick={() => set({ contributors: form.contributors.filter((_, j) => j !== i) })}
                          className="inline-flex items-center rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 dark:text-slate-300 dark:hover:bg-slate-800">
                    <Trash2 aria-hidden className="h-4 w-4" />
                  </button>
                </div>
              ))}
              {fieldError(fields, "contributors", t) && (
                <span role="alert" className={errorClass}>{fieldError(fields, "contributors", t)}</span>
              )}
              <div>
                <Button onClick={() => set({ contributors: [...form.contributors, { key: `new-${Date.now()}-${form.contributors.length}`, name: "", affiliation: "", registration: null }] })} disabled={readOnly}>
                  <span className="inline-flex items-center gap-1"><Plus aria-hidden className="h-4 w-4" />{t("Add contributor")}</span>
                </Button>
              </div>
            </fieldset>
          )}
          <Field label={t("Internal note")} error={fieldError(fields, "internal_note", t)} hint={t("Only visible to the team.")}>
            <TextArea rows={3} value={form.internal_note} onChange={(e) => set({ internal_note: e.target.value })} />
          </Field>
        </fieldset>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{readOnly ? t("Close") : t("Cancel")}</Button>
          {!readOnly && <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>}
        </div>
      </form>
    </Dialog>
  );
}

// --- Notify dialog ---------------------------------------------------------------------

function NotifyDialog({ eventId, count, onClose, onSent }: {
  eventId: number; count: number; onClose: () => void; onSent: (sent: number) => void;
}) {
  const { t } = useTranslation();
  const confirm = useConfirm();
  const [note, setNote] = useState({ de: "", en: "" });
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const fields = errorFields(error);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    const ok = await confirm({
      title: t("Notify decisions?"),
      body: t("{{count}} decisions will be communicated by e-mail. This cannot be undone, and the decisions can no longer be changed afterwards.", { count }),
      confirmLabel: t("Send"),
    });
    if (!ok) return;
    setBusy(true);
    try {
      onSent((await notifyDecisions(eventId, note.de, note.en)).sent);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  const noteError = [fieldError(fields, "note_de", t), fieldError(fields, "note_en", t)].filter(Boolean).join(" ");
  return (
    <Dialog title={t("Notify decisions")} onClose={onClose} wide>
      <form className="space-y-4" onSubmit={send} noValidate>
        <p className="text-sm">{t("Everyone whose contribution was accepted or not accepted since the last time gets one e-mail.")}</p>
        <ErrorNote error={error} shownFields={["note_de", "note_en"]} />
        <div>
          <TranslatableField label={t("Accompanying text")} multiline rows={5} labelClassName={labelClass}
                             hint={t("Optional. Added to every e-mail in the recipient's language.")}
                             values={note} onChange={(lang, value) => setNote((n) => ({ ...n, [lang]: value }))} />
          {noteError && <span role="alert" className={errorClass}>{noteError}</span>}
        </div>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose} disabled={busy}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={busy}>{t("Notify decisions ({{count}})", { count })}</Button>
        </div>
      </form>
    </Dialog>
  );
}

// --- Tracks ----------------------------------------------------------------------------

function TrackSection({ eventId, tracks, readOnly, onChanged }: {
  eventId: number; tracks: Track[]; readOnly: boolean; onChanged: () => void;
}) {
  const { t, i18n } = useTranslation();
  const confirm = useConfirm();
  const [editing, setEditing] = useState<Track | "new" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function move(track: Track, delta: -1 | 1) {
    if (busy) return;
    setBusy(true);
    try {
      await orderTracks(eventId, moveId(tracks.map((x) => x.id), track.id, delta));
      setError(null);
      onChanged();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  async function remove(track: Track) {
    const ok = await confirm({
      title: t("Delete the track \"{{name}}\"?", { name: trackName(track, i18n.language) }),
      body: t("Contributions of this track stay but lose their track."),
      confirmLabel: t("Delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await deleteTrack(eventId, track.id);
      setError(null);
      onChanged();
    } catch (err) {
      setError(err);
    }
  }

  const arrow = "inline-flex items-center rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100";

  return (
    <section className="space-y-3" aria-labelledby="tracks-heading">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="tracks-heading" className="text-base font-semibold">{t("Tracks")}</h2>
        {!readOnly && (
          <Button onClick={() => { setError(null); setEditing("new"); }}><AddLabel>{t("New track")}</AddLabel></Button>
        )}
      </div>
      <p className="text-sm text-slate-600 dark:text-slate-400">
        {t("Tracks group the program thematically. Each contribution can belong to one track.")}
      </p>
      <ErrorNote error={error} />
      {tracks.length === 0 && <EmptyState>{t("There are no tracks yet.")}</EmptyState>}
      {tracks.length > 0 && (
        <Card>
          <Table head={[t("Name"), <span key="a" className="sr-only">{t("Actions")}</span>]}>
            {tracks.map((tr, i) => (
              <tr key={tr.id}>
                <td className="px-3 py-2">
                  <span className="inline-flex items-center gap-2 font-medium"><TrackDot color={tr.color} />{trackName(tr, i18n.language)}</span>
                </td>
                <td className="px-3 py-2">
                  {!readOnly && (
                    <div className="flex flex-wrap items-center justify-end gap-1">
                      <button type="button" disabled={busy || i === 0} onClick={() => void move(tr, -1)}
                              title={t("Move up")} aria-label={t("Move \"{{title}}\" up", { title: trackName(tr, i18n.language) })} className={arrow}>
                        <ArrowUp aria-hidden className="h-4 w-4" />
                      </button>
                      <button type="button" disabled={busy || i === tracks.length - 1} onClick={() => void move(tr, 1)}
                              title={t("Move down")} aria-label={t("Move \"{{title}}\" down", { title: trackName(tr, i18n.language) })} className={arrow}>
                        <ArrowDown aria-hidden className="h-4 w-4" />
                      </button>
                      <RowActions onEdit={() => { setError(null); setEditing(tr); }} onDelete={() => void remove(tr)} />
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {editing && (
        <TrackDialog eventId={eventId} track={editing === "new" ? null : editing} onClose={() => setEditing(null)}
                     onSaved={() => { setEditing(null); onChanged(); }} />
      )}
    </section>
  );
}

function TrackDialog({ eventId, track, onClose, onSaved }: {
  eventId: number; track: Track | null; onClose: () => void; onSaved: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState({ name_de: track?.name_de ?? "", name_en: track?.name_en ?? "", color: track?.color ?? "blue" });
  const [error, setError] = useState<unknown>(null);
  const [saving, setSaving] = useState(false);
  const fields = errorFields(error);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      if (track) await patchTrack(eventId, track.id, form);
      else await createTrack(eventId, form);
      onSaved();
    } catch (err) {
      setError(err);
    } finally {
      setSaving(false);
    }
  }

  const nameError = [fieldError(fields, "name_de", t), fieldError(fields, "name_en", t)].filter(Boolean).join(" ");
  return (
    <Dialog title={track ? t("Edit track") : t("New track")} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} shownFields={["name_de", "name_en", "color"]} />
        <div>
          <TranslatableField label={t("Name")} required labelClassName={labelClass} hint={t("The German name is required.")}
                             values={{ de: form.name_de, en: form.name_en }}
                             onChange={(lang, value) => setForm((f) => ({ ...f, [`name_${lang}`]: value }))} />
          {nameError && <span role="alert" className={errorClass}>{nameError}</span>}
        </div>
        <fieldset>
          <legend className={labelClass}>{t("Colour")}</legend>
          <div className="mt-1 flex flex-wrap gap-2" role="radiogroup" aria-label={t("Colour")}>
            {TRACK_COLORS.map((c) => (
              <button key={c} type="button" role="radio" aria-checked={form.color === c}
                      title={t(COLOR_NAMES[c])} aria-label={t(COLOR_NAMES[c])}
                      onClick={() => setForm((f) => ({ ...f, color: c }))}
                      className={`h-8 w-8 rounded-full ${TRACK_SWATCH[c]} focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${
                        form.color === c ? "ring-2 ring-offset-2 ring-slate-900 dark:ring-slate-100 dark:ring-offset-slate-900" : ""}`} />
            ))}
          </div>
          {fieldError(fields, "color", t) && <span role="alert" className={errorClass}>{fieldError(fields, "color", t)}</span>}
        </fieldset>
        <div className="flex justify-end gap-2">
          <Button onClick={onClose}>{t("Cancel")}</Button>
          <Button type="submit" variant="primary" disabled={saving}>{t("Save")}</Button>
        </div>
      </form>
    </Dialog>
  );
}
