// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Schedule…": the keyboard and dialog path to place an item on any day, move it, or take it
 *  out of the plan. Saves through `applyMove`, so a stale item is handled as for dragging. */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { getPlan, placeItem } from "../../../api/manage";
import type { Plan, PlanItem } from "../../../api/types";
import { useConfirm } from "../../../components/ConfirmProvider";
import { Dialog } from "../../../components/Dialog";
import { Button, ErrorNote, Field, Select } from "../../../components/ui";
import { localized } from "../../../lib/i18nFields";
import { isPlaced, startOnGrid, timeOptions } from "../../../lib/planner";
import { applyMove, type MoveResult } from "./applyMove";
import { planItemTitle } from "./PlannerGrid";

export const PLENARY = "plenary";

/** Times of the day's grid plus `extra` (e.g. a stored time outside the day's hours). */
export function timesWithExtra(options: string[], extra: string | null): string[] {
  return extra !== null && !options.includes(extra) ? [...options, extra].sort() : options;
}

export const dayOptionLabel = (date: string, lang: string): string =>
  new Intl.DateTimeFormat(lang, { weekday: "short", day: "2-digit", month: "2-digit", year: "numeric", timeZone: "UTC" })
    .format(new Date(`${date}T00:00:00Z`));

export function PlaceDialog({ eventId, item, plan, onDone, onClose }: {
  eventId: number;
  item: PlanItem;
  plan: Plan;
  /** Gets the result (new plan, or error and reloaded plan); the dialog stays open only when
   *  the save failed without a reload, so that the user can fix the input. */
  onDone: (result: MoveResult) => void;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const confirm = useConfirm();
  const placed = isPlaced(item);
  const isBreak = item.kind === "break";
  const [date, setDate] = useState(() =>
    item.date !== null && plan.days.some((d) => d.date === item.date) ? item.date : (plan.days[0]?.date ?? ""));
  // A stored start off the current grid is replaced by the nearest grid time (and said so).
  const stored = startOnGrid(item.start_time, plan.snap_minutes);
  const offGrid = item.start_time !== null && stored !== item.start_time;
  const [time, setTime] = useState(stored ?? "");
  const [room, setRoom] = useState(() => {
    if (isBreak || item.plenary) return PLENARY;
    if (item.room !== null) return String(item.room);
    return plan.rooms.length ? String(plan.rooms[0].id) : PLENARY;
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);

  const day = plan.days.find((d) => d.date === date);
  const grid = day ? timeOptions(day, plan.snap_minutes) : [];
  const times = timesWithExtra(grid, stored !== null && date === item.date ? stored : null);
  const selectedTime = times.includes(time) ? time : (times[0] ?? "");

  async function finish(placement: { date: string | null; start_time: string | null; room: number | null; plenary: boolean }) {
    if (saving) return;
    setSaving(true);
    const result = await applyMove(eventId, item.id, { version: item.version, ...placement }, { placeItem, getPlan });
    setSaving(false);
    setError(result.error ?? null);
    if (result.plan || !result.error) onDone(result);
    if (!result.error || result.reloaded) onClose();
  }

  function save(e: React.FormEvent) {
    e.preventDefault();
    if (!day || !selectedTime) return;
    const plenary = isBreak || room === PLENARY;
    void finish({ date, start_time: selectedTime, room: plenary ? null : Number(room), plenary });
  }

  async function unplace() {
    const ok = await confirm({
      title: t("Take \"{{title}}\" out of the plan?", { title: planItemTitle(item, lang) }),
      body: t("It goes back to \"Not scheduled yet\"."),
      confirmLabel: t("Take out of the plan"),
      destructive: true,
    });
    if (ok) void finish({ date: null, start_time: null, room: null, plenary: false });
  }

  return (
    <Dialog title={t("Schedule \"{{title}}\"", { title: planItemTitle(item, lang) })} onClose={onClose}>
      <form className="space-y-4" onSubmit={save} noValidate>
        <ErrorNote error={error} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t("Day")}>
            <Select value={date} onChange={(e) => setDate(e.target.value)}>
              {plan.days.map((d) => <option key={d.date} value={d.date}>{dayOptionLabel(d.date, lang)}</option>)}
            </Select>
          </Field>
          <Field label={t("Time of day")}
                 hint={offGrid ? t("The stored time {{time}} is off the current grid; the nearest grid time is preselected.", { time: item.start_time }) : undefined}>
            <Select value={selectedTime} onChange={(e) => setTime(e.target.value)}>
              {times.map((x) => <option key={x} value={x}>{x}</option>)}
            </Select>
          </Field>
        </div>
        <Field label={t("Room")} hint={isBreak ? t("A break always belongs to the plenary.") : undefined}>
          <Select value={isBreak ? PLENARY : room} disabled={isBreak} onChange={(e) => setRoom(e.target.value)}>
            <option value={PLENARY}>{t("Plenary (all rooms)")}</option>
            {plan.rooms.map((r) => <option key={r.id} value={r.id}>{localized(r.name_de, r.name_en, lang)}</option>)}
          </Select>
        </Field>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            {placed && <Button variant="danger" onClick={() => void unplace()} disabled={saving}>{t("Take out of the plan")}</Button>}
          </div>
          <div className="flex gap-2">
            <Button onClick={onClose}>{t("Cancel")}</Button>
            <Button type="submit" variant="primary" disabled={saving || !day || !selectedTime}>{t("Save")}</Button>
          </div>
        </div>
      </form>
    </Dialog>
  );
}
