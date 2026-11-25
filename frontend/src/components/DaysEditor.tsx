// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** The days of an event: per day a date, a start time and a duration on the
 *  15-minute grid, plus the computed end. A stored value off the grid (legacy
 *  data) is kept as an extra marked option, so nothing changes silently. */
import { useTranslation } from "react-i18next";
import type { ScheduleLimits } from "../api/types";
import {
  durationOptions, endTime, formatDuration, nextDay, timeOptions, type DayForm,
} from "../lib/schedule";
import { Button, Select, TextInput } from "./ui";

export function DaysEditor({ label, hint, error, days, onChange, limits, disabled = false, allowAdd = true }: {
  /** Group label; hint and error are shown below (not a Field: it would nest labels). */
  label: string;
  hint?: string;
  error?: string;
  days: DayForm[];
  onChange: (days: DayForm[]) => void;
  limits: ScheduleLimits;
  disabled?: boolean;
  allowAdd?: boolean;
}) {
  const { t } = useTranslation();
  const times = timeOptions(limits);
  const durations = durationOptions(limits);
  const update = (i: number, patch: Partial<DayForm>) =>
    onChange(days.map((d, j) => (j === i ? { ...d, ...patch } : d)));

  return (
    <fieldset className="space-y-3">
      <legend className="mb-1 text-sm font-medium text-slate-700 dark:text-slate-300">{label}</legend>
      {days.map((day, i) => {
        const end = endTime(day);
        const startOff = !times.includes(day.start_time);
        const durationOff = !durations.includes(day.duration_minutes);
        return (
          <div key={i} className="flex flex-wrap items-end gap-3">
            <label className="block text-sm">
              <span className="mb-1 block font-medium">{t("Date")}</span>
              <TextInput type="date" required value={day.date} disabled={disabled}
                         onChange={(e) => update(i, { date: e.target.value })} />
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium">{t("Start")}</span>
              <Select value={day.start_time} disabled={disabled}
                      onChange={(e) => update(i, { start_time: e.target.value })}>
                {startOff && <option value={day.start_time}>{`${day.start_time} (${t("previous")})`}</option>}
                {times.map((v) => <option key={v} value={v}>{v}</option>)}
              </Select>
            </label>
            <label className="block text-sm">
              <span className="mb-1 block font-medium">{t("Duration")}</span>
              <Select value={day.duration_minutes} disabled={disabled}
                      onChange={(e) => update(i, { duration_minutes: Number(e.target.value) })}>
                {durationOff && (
                  <option value={day.duration_minutes}>
                    {`${formatDuration(day.duration_minutes)} (${t("previous")})`}
                  </option>
                )}
                {durations.map((v) => <option key={v} value={v}>{formatDuration(v)}</option>)}
              </Select>
            </label>
            <span className="pb-2 text-sm text-slate-600 dark:text-slate-300">
              {end.nextDay ? t("until {{time}} (next day)", { time: end.time }) : t("until {{time}}", { time: end.time })}
            </span>
            {days.length > 1 && !disabled && (
              <Button variant="danger" aria-label={t("Remove day {{date}}", { date: day.date })}
                      onClick={() => onChange(days.filter((_, j) => j !== i))}>
                {t("Remove")}
              </Button>
            )}
          </div>
        );
      })}
      {allowAdd && !disabled && days.length < limits.max_days && days.length > 0 && (
        <Button onClick={() => onChange([...days, nextDay(days)])}>{t("Add day")}</Button>
      )}
      {hint && !error && <p className="text-xs text-slate-500">{hint}</p>}
      {error && <p role="alert" className="text-xs text-red-700 dark:text-red-400">{error}</p>}
    </fieldset>
  );
}
