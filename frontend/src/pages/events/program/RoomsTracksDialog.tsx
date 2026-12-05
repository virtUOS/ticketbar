// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Rooms & tracks": two lists with create, rename (German and English with translation
 *  suggestion), order and delete. Tracks also have a colour. Every change reloads the plan. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ArrowDown, ArrowUp } from "lucide-react";
import { TranslatableField } from "@basicbar/ui";
import {
  createRoom, createTrack, deleteRoom, deleteTrack, getPlan, orderRooms, orderTracks, patchRoom, patchTrack,
} from "../../../api/manage";
import type { Plan } from "../../../api/types";
import { useConfirm } from "../../../components/ConfirmProvider";
import { Dialog } from "../../../components/Dialog";
import { RowActions } from "../../../components/RowActions";
import { AddLabel, Button, ErrorNote } from "../../../components/ui";
import { TRACK_COLORS, TRACK_SWATCH, type TrackColor } from "../../../lib/contributions";
import { errorFields, fieldError } from "../../../lib/errors";
import { localized } from "../../../lib/i18nFields";
import { moveId } from "../../../lib/pages";
import { isPlaced } from "../../../lib/planner";
import { COLOR_NAMES, TrackDot } from "../EventContributions";
import { errorClass, labelClass } from "../EventEditor";

interface Entry { id: number; name_de: string; name_en: string; color?: string }
interface Form { name_de: string; name_en: string; color: string }

interface Config {
  heading: string;
  newLabel: string;
  withColor: boolean;
  entries: Entry[];
  create: (form: Form) => Promise<unknown>;
  patch: (id: number, form: Form) => Promise<unknown>;
  order: (ids: number[]) => Promise<unknown>;
  /** Asks and deletes; false when the user cancelled. */
  remove: (entry: Entry) => Promise<boolean>;
}

const arrow = "inline-flex items-center rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-slate-100";

export function RoomsTracksDialog({ eventId, plan, onPlan, onClose }: {
  eventId: number; plan: Plan; onPlan: (plan: Plan) => void; onClose: () => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const confirm = useConfirm();
  const reload = async () => onPlan(await getPlan(eventId));

  const rooms: Config = {
    heading: t("Rooms"), newLabel: t("New room"), withColor: false, entries: plan.rooms,
    create: (f) => createRoom(eventId, { name_de: f.name_de, name_en: f.name_en }),
    patch: (id, f) => patchRoom(eventId, id, { name_de: f.name_de, name_en: f.name_en }),
    order: (ids) => orderRooms(eventId, ids),
    remove: async (room) => {
      // Count from a fresh plan: the page's plan can be stale (others plan at the same time).
      const fresh = await getPlan(eventId);
      onPlan(fresh);
      const count = fresh.items.filter((i) => i.room === room.id && isPlaced(i)).length;
      const ok = await confirm({
        title: t("Delete the room \"{{name}}\"?", { name: localized(room.name_de, room.name_en, lang) }),
        body: count > 0
          ? t("This room has {{count}} scheduled items. They go back to \"Not scheduled yet\".", { count })
          : t("The room has no scheduled items."),
        confirmLabel: t("Delete"),
        destructive: true,
      });
      if (ok) await deleteRoom(eventId, room.id);
      return ok;
    },
  };
  const tracks: Config = {
    heading: t("Tracks"), newLabel: t("New track"), withColor: true, entries: plan.tracks,
    create: (f) => createTrack(eventId, f),
    patch: (id, f) => patchTrack(eventId, id, f),
    order: (ids) => orderTracks(eventId, ids),
    remove: async (track) => {
      const ok = await confirm({
        title: t("Delete the track \"{{name}}\"?", { name: localized(track.name_de, track.name_en, lang) }),
        body: t("Contributions of this track stay but lose their track."),
        confirmLabel: t("Delete"),
        destructive: true,
      });
      if (ok) await deleteTrack(eventId, track.id);
      return ok;
    },
  };

  return (
    <Dialog title={t("Rooms & tracks")} onClose={onClose} wide>
      <div className="space-y-6">
        <p className="text-sm text-slate-600 dark:text-slate-300">
          {t("Rooms are the columns of the grid. Tracks group the program thematically and give the cards their colour.")}
        </p>
        <Section config={rooms} reload={reload} />
        <Section config={tracks} reload={reload} />
        <div className="flex justify-end"><Button onClick={onClose}>{t("Close")}</Button></div>
      </div>
    </Dialog>
  );
}

function Section({ config, reload }: { config: Config; reload: () => Promise<void> }) {
  const { t, i18n } = useTranslation();
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const { entries } = config;

  /** Runs a change and reloads the plan; false (and the error shown) when it failed. */
  async function run(action: () => Promise<unknown>): Promise<boolean> {
    if (busy) return false;
    setBusy(true);
    try {
      const done = await action();
      setError(null);
      await reload();
      return done !== false;
    } catch (err) {
      setError(err);
      return false;
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-2" aria-label={config.heading}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold">{config.heading}</h3>
        <Button disabled={busy || editing === "new"} onClick={() => { setError(null); setEditing("new"); }}>
          <AddLabel>{config.newLabel}</AddLabel>
        </Button>
      </div>
      <ErrorNote error={error} shownFields={["name_de", "name_en", "color"]} />
      {entries.length === 0 && editing !== "new" && (
        <p className="text-sm text-slate-500">{config.withColor ? t("There are no tracks yet.") : t("There are no rooms yet.")}</p>
      )}
      <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 dark:divide-slate-800 dark:border-slate-800">
        {entries.map((entry, i) => {
          const name = localized(entry.name_de, entry.name_en, i18n.language);
          return (
            <li key={entry.id} className="px-3 py-2">
              {editing === entry.id ? (
                <NameForm entry={entry} withColor={config.withColor} error={error} busy={busy}
                          onCancel={() => setEditing(null)}
                          onSave={async (form) => { if (await run(() => config.patch(entry.id, form))) setEditing(null); }} />
              ) : (
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-2 font-medium">
                    {config.withColor && <TrackDot color={entry.color ?? ""} />}{name}
                  </span>
                  <div className="flex items-center gap-1">
                    <button type="button" disabled={busy || i === 0} title={t("Move up")} className={arrow}
                            aria-label={t("Move \"{{title}}\" up", { title: name })}
                            onClick={() => void run(() => config.order(moveId(entries.map((x) => x.id), entry.id, -1)))}>
                      <ArrowUp aria-hidden className="h-4 w-4" />
                    </button>
                    <button type="button" disabled={busy || i === entries.length - 1} title={t("Move down")} className={arrow}
                            aria-label={t("Move \"{{title}}\" down", { title: name })}
                            onClick={() => void run(() => config.order(moveId(entries.map((x) => x.id), entry.id, 1)))}>
                      <ArrowDown aria-hidden className="h-4 w-4" />
                    </button>
                    <RowActions disabled={busy} onEdit={() => { setError(null); setEditing(entry.id); }}
                                onDelete={() => void run(() => config.remove(entry))} />
                  </div>
                </div>
              )}
            </li>
          );
        })}
        {editing === "new" && (
          <li className="px-3 py-2">
            <NameForm entry={null} withColor={config.withColor} error={error} busy={busy}
                      onCancel={() => setEditing(null)}
                      onSave={async (form) => { if (await run(() => config.create(form))) setEditing(null); }} />
          </li>
        )}
      </ul>
    </section>
  );
}

function NameForm({ entry, withColor, error, busy, onSave, onCancel }: {
  entry: Entry | null; withColor: boolean; error: unknown; busy: boolean;
  onSave: (form: Form) => void; onCancel: () => void;
}) {
  const { t } = useTranslation();
  const [form, setForm] = useState<Form>({ name_de: entry?.name_de ?? "", name_en: entry?.name_en ?? "", color: entry?.color ?? "blue" });
  const fields = errorFields(error);
  const nameError = [fieldError(fields, "name_de", t), fieldError(fields, "name_en", t)].filter(Boolean).join(" ");
  return (
    <form className="space-y-3" noValidate onSubmit={(e) => { e.preventDefault(); onSave(form); }}>
      <div>
        <TranslatableField label={t("Name")} required labelClassName={labelClass} hint={t("The German name is required.")}
                           values={{ de: form.name_de, en: form.name_en }}
                           onChange={(lang, value) => setForm((f) => ({ ...f, [`name_${lang}`]: value }))} />
        {nameError && <span role="alert" className={errorClass}>{nameError}</span>}
      </div>
      {withColor && (
        <fieldset>
          <legend className={labelClass}>{t("Colour")}</legend>
          <div className="mt-1 flex flex-wrap gap-2" role="radiogroup" aria-label={t("Colour")}>
            {TRACK_COLORS.map((c: TrackColor) => (
              <button key={c} type="button" role="radio" aria-checked={form.color === c}
                      title={t(COLOR_NAMES[c])} aria-label={t(COLOR_NAMES[c])}
                      onClick={() => setForm((f) => ({ ...f, color: c }))}
                      className={`h-8 w-8 rounded-full ${TRACK_SWATCH[c]} focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600 ${
                        form.color === c ? "ring-2 ring-offset-2 ring-slate-900 dark:ring-slate-100 dark:ring-offset-slate-900" : ""}`} />
            ))}
          </div>
        </fieldset>
      )}
      <div className="flex justify-end gap-2">
        <Button onClick={onCancel}>{t("Cancel")}</Button>
        <Button type="submit" variant="primary" disabled={busy}>{t("Save")}</Button>
      </div>
    </form>
  );
}
