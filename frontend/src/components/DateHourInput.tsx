// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Date plus full hour, for points in time where minutes add nothing (e.g. when a quota opens).
 *  Value and onChange use the `datetime-local` format "YYYY-MM-DDTHH:mm" (Berlin wall time), so
 *  `toLocalInput`/`fromLocalInput` work unchanged. Use inside a `Field`: the date input takes the
 *  field's label, the hour select carries its own accessible name. */
import { useTranslation } from "react-i18next";
import { hourOptions, splitLocal, withDate, withHour } from "../lib/datetime";
import { Select, TextInput } from "./ui";

export function DateHourInput({ value, onChange, required = false }: {
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
}) {
  const { t } = useTranslation();
  const { date, time } = splitLocal(value);
  return (
    <span className="flex gap-2">
      <TextInput type="date" className="min-w-0 flex-1" required={required} value={date}
                 onChange={(e) => onChange(withDate(value, e.target.value))} />
      <Select aria-label={t("Time")} className="w-28 shrink-0" disabled={!date} value={time}
              onChange={(e) => onChange(withHour(value, e.target.value))}>
        {!date && <option value="">–</option>}
        {hourOptions(time).map((o) => (
          <option key={o.value} value={o.value}>
            {o.previous ? `${o.value} (${t("previous")})` : o.value}
          </option>
        ))}
      </Select>
    </span>
  );
}
