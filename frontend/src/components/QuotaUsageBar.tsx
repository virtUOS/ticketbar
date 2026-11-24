// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Seat usage of one quota: bar with confirmed / provisional / free seats,
 *  numbers next to it, the waiting list as text. Numbers count people
 *  (participants plus companions). */
import { useTranslation } from "react-i18next";
import type { QuotaUsage } from "../api/types";
import { usageSegments } from "../lib/usage";

export function QuotaUsageBar({ quota, name }: { quota: QuotaUsage & { seats: number }; name?: string }) {
  const { t } = useTranslation();
  const s = usageSegments(quota);
  const held = s.confirmed + s.pending;
  const total = Math.max(quota.seats, held);
  const pct = (n: number) => (total ? `${(n / total) * 100}%` : "0%");
  const summary = t("{{held}} of {{seats}} seats taken", { held, seats: quota.seats });
  const details = [
    t("{{n}} confirmed", { n: s.confirmed }),
    s.pending ? t("{{n}} provisional", { n: s.pending }) : null,
    quota.waitlisted ? t("{{n}} on the waiting list", { n: quota.waitlisted }) : null,
  ].filter(Boolean).join(", ");
  return (
    <div className="min-w-40">
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-x-2 text-xs">
        {name && <span className="font-medium text-slate-700 dark:text-slate-200">{name}</span>}
        <span className="tabular-nums text-slate-600 dark:text-slate-300">{summary}</span>
      </div>
      <div role="img" aria-label={`${name ? `${name}: ` : ""}${summary} (${details})`}
           className="flex h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <span className="bg-emerald-600 dark:bg-emerald-500" style={{ width: pct(s.confirmed) }} />
        <span className="bg-amber-400 dark:bg-amber-500" style={{ width: pct(s.pending) }} />
      </div>
      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
        {details}
        {s.overflow > 0 && <> · <span className="text-red-700 dark:text-red-400">{t("{{n}} over the seats", { n: s.overflow })}</span></>}
      </p>
    </div>
  );
}
