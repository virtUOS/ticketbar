// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** The days of an event: per day a date, a start time (15-minute grid) and a
 *  duration in hours and minutes, plus the computed end. With no days (draft,
 *  date still open) only "Add day" is shown; such a draft may drop its last day again (`minDays` 0). A stored value off the grid (legacy
 *  data) is kept as an extra marked option, so nothing changes silently. */
import { useEffect, useId, useRef } from "react";
import { useTranslation } from "react-i18next";
import type { ScheduleLimits } from "../api/types";
import {
  combineDuration, endTime, formatDuration, hourOptions, minuteOptions, nextDay, timeOptions, type DayForm,
} from "../lib/schedule";
import { Button, Select, TextInput } from "./ui";

export function DaysEditor({ label, hint, error, days, onChange, limits, disabled = false, minDays = 1 }: {
  /** Group label; hint and error are shown below (not a Field: it would nest labels). */
  label: string;
  hint?: string;
  error?: string;
  days: DayForm[];
  onChange: (days: DayForm[]) => void;
  limits: ScheduleLimits;
  disabled?: boolean;
  /** How many days must stay: 1 normally, 0 for a draft that had no days (date still open). */
  minDays?: number;
}) {
  const { t } = useTranslation();
  const times = timeOptions(limits);
  const hours = hourOptions(limits);
  const baseId = useId();
  const hintId = `${baseId}-hint`;
  const errorId = `${baseId}-error`;
  const invalid = error ? true : undefined;
  const describedBy = error ? errorId : hint ? hintId : undefined;

  // Stable row ids (client-only, never sent): rows keep their DOM identity
  // when one is removed. Re-synced when the parent replaces the list.
  const nextId = useRef(0);
  const rowIds = useRef<number[]>([]);
  while (rowIds.current.length < days.length) rowIds.current.push(nextId.current++);
  rowIds.current.length = days.length;

  // Focus after a removal: the previous row's remove button, else "Add day", else the fieldset.
  const fieldsetRef = useRef<HTMLFieldSetElement>(null);
  const addRef = useRef<HTMLButtonElement>(null);
  const removeRefs = useRef(new Map<number, HTMLButtonElement | null>());
  const focusAfter = useRef<number | null | undefined>(undefined);
  useEffect(() => {
    if (focusAfter.current === undefined) return;
    const target = (focusAfter.current !== null ? removeRefs.current.get(focusAfter.current) : null)
      ?? addRef.current ?? fieldsetRef.current;
    focusAfter.current = undefined;
    target?.focus();
  });
  const remove = (i: number) => {
    const ids = rowIds.current;
    const remaining = ids.filter((_, j) => j !== i);
    focusAfter.current = remaining.length > 1 ? remaining[Math.max(i - 1, 0)] : null;
    removeRefs.current.delete(ids[i]);
    rowIds.current = remaining;
    onChange(days.filter((_, j) => j !== i));
  };
  const add = () => {
    rowIds.current = [...rowIds.current, nextId.current++];
    onChange([...days, nextDay(days)]);
  };
  const update = (i: number, patch: Partial<DayForm>) =>
    onChange(days.map((d, j) => (j === i ? { ...d, ...patch } : d)));

  return (
    <fieldset ref={fieldsetRef} tabIndex={-1} aria-describedby={describedBy} className="space-y-3 focus:outline-none">
      <legend className="mb-1 text-sm font-medium text-slate-700 dark:text-slate-300">{label}</legend>
      {days.map((day, i) => {
        const end = endTime(day);
        const startOff = !times.includes(day.start_time);
        // The selects are derived from the stored value, so an off-grid legacy duration
        // stays visible (extra "(bisher)" option) and is saved unchanged until touched.
        const h = Math.floor(day.duration_minutes / 60);
        const m = day.duration_minutes % 60;
        const minutes = minuteOptions(limits, h);
        const setDuration = (nh: number, nm: number) =>
          update(i, { duration_minutes: combineDuration(limits, nh, nm) });
        return (
          <div key={rowIds.current[i]} role="group" aria-label={t("Day {{n}}", { n: i + 1 })}
               className="flex flex-wrap items-end gap-3">
            <label className="block text-sm">
              <span className="mb-1 block font-medium">{t("Date")}</span>
              <TextInput type="date" required aria-invalid={invalid} value={day.date} disabled={disabled}
                         onChange={(e) => update(i, { date: e.target.value })} />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium">{t("Start")}</span>
              <Select value={day.start_time} aria-invalid={invalid} disabled={disabled}
                      onChange={(e) => update(i, { start_time: e.target.value })}>
                {startOff && <option value={day.start_time}>{`${day.start_time} (${t("previous")})`}</option>}
                {times.map((v) => <option key={v} value={v}>{v}</option>)}
              </Select>
            </label>
            <div role="group" aria-label={t("Duration")} className="flex gap-3">
              <label className="block text-sm">
                <span className="mb-1 block font-medium">{t("Hours")}</span>
                <Select value={h} aria-invalid={invalid} disabled={disabled}
                        onChange={(e) => setDuration(Number(e.target.value), m)}>
                  {!hours.includes(h) && <option value={h}>{h}</option>}
                  {hours.map((v) => <option key={v} value={v}>{v}</option>)}
                </Select>
              </label>
              <label className="block text-sm">
                <span className="mb-1 block font-medium">{t("Minutes")}</span>
                <Select value={m} aria-invalid={invalid} disabled={disabled}
                        onChange={(e) => setDuration(h, Number(e.target.value))}>
                  {!minutes.includes(m) && (
                    <option value={m}>{`${formatDuration(day.duration_minutes)} (${t("previous")})`}</option>
                  )}
                  {minutes.map((v) => <option key={v} value={v}>{String(v).padStart(2, "0")}</option>)}
                </Select>
              </label>
            </div>
            <span className="pb-2 text-sm text-slate-600 dark:text-slate-300">
              {end.nextDay ? t("until {{time}} (next day)", { time: end.time }) : t("until {{time}}", { time: end.time })}
            </span>
            {days.length > minDays && !disabled && (
              <Button variant="danger" ref={(el) => { removeRefs.current.set(rowIds.current[i], el); }} aria-label={t("Remove day {{date}}", { date: day.date })}
                      onClick={() => remove(i)}>
                {t("Remove")}
              </Button>
            )}
          </div>
        );
      })}
      {!disabled && days.length < limits.max_days && (
        <Button ref={addRef} onClick={add}>{t("Add day")}</Button>
      )}
      {hint && !error && <p id={hintId} className="text-xs text-slate-500">{hint}</p>}
      {error && <p id={errorId} role="alert" className="text-xs text-red-700 dark:text-red-400">{error}</p>}
    </fieldset>
  );
}
