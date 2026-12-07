// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Participation" card of the event overview: total seats with the rules for confirming and for a
 *  full event, over one silent default quota. Presentational; `EventOverview` loads and saves. */
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { Quota } from "../../api/types";
import { Card, ErrorNote, Field, Select, TextInput } from "../../components/ui";
import { capacityMode, type CapacityForm } from "../../lib/capacity";
import { ACCEPTANCE_HINT, WHEN_FULL_HINT } from "./EventQuotas";

const linkClass = "text-brand-800 underline-offset-2 hover:underline dark:text-brand-200";

export function CapacityCard({ quotas, loadError, form, onChange, error, readOnly, eventId }: {
  quotas: Quota[] | null;
  /** Why the quotas could not be loaded (shown instead of the fields). */
  loadError?: unknown;
  form: CapacityForm;
  onChange: (p: Partial<CapacityForm>) => void;
  error?: string;
  readOnly: boolean;
  eventId: number;
}) {
  const { t } = useTranslation();
  const to = `/veranstaltungen/${eventId}/kontingente`;
  const mode = quotas ? capacityMode(quotas) : null;
  return (
    <Card className="space-y-4">
      <h2 className="text-base font-semibold">{t("Participation")}</h2>
      {!mode && (loadError
        ? <ErrorNote error={loadError} />
        : <p className="text-sm text-slate-600 dark:text-slate-300">{t("Loading…")}</p>)}
      {mode?.kind === "split" && (
        <p className="text-sm">
          {mode.count === 1
            ? t("{{seats}} seats in one quota with its own rules", { seats: mode.seats })
            : t("{{seats}} seats in {{count}} quotas", { seats: mode.seats, count: mode.count })}
          {" "}
          <Link to={to} className={linkClass}>{t("Edit quotas")}</Link>
        </p>
      )}
      {mode?.kind === "simple" && (
        <>
          <Field label={t("Total seats")} error={error}>
            <TextInput type="number" min={0} className="max-w-32" value={form.seats} disabled={readOnly}
                       onChange={(e) => onChange({ seats: e.target.value })} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("Confirm registrations")} hint={t(ACCEPTANCE_HINT[form.acceptance])}>
              <Select value={form.acceptance} disabled={readOnly}
                      onChange={(e) => onChange({ acceptance: e.target.value as CapacityForm["acceptance"] })}>
                <option value="auto">{t("Automatic")}</option>
                <option value="review">{t("After review by the team")}</option>
              </Select>
            </Field>
            <Field label={t("When all seats are taken")} hint={t(WHEN_FULL_HINT[form.when_full])}>
              <Select value={form.when_full} disabled={readOnly}
                      onChange={(e) => onChange({ when_full: e.target.value as CapacityForm["when_full"] })}>
                <option value="waitlist">{t("Waiting list")}</option>
                <option value="closed">{t("No further registrations")}</option>
              </Select>
            </Field>
          </div>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            {t("Need early-bird seats or a reserve with invitation codes?")}{" "}
            <Link to={to} className={linkClass}>{t("Split into quotas")}</Link>
          </p>
        </>
      )}
    </Card>
  );
}
