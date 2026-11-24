// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Outcome of a bulk request, one line per entry ("Ada – OK", "Bob – <error text>"). */
import { useTranslation } from "react-i18next";
import type { ResultRow } from "../lib/participants";
import { Button } from "./ui";

export function ResultList({ title, rows, onClose }: { title: string; rows: ResultRow[]; onClose: () => void }) {
  const { t } = useTranslation();
  const failed = rows.filter((r) => !r.ok).length;
  return (
    <section role="status" aria-label={title}
             className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm dark:border-slate-800 dark:bg-slate-900/50">
      <div className="mb-2 flex items-start justify-between gap-3">
        <div>
          <h3 className="font-semibold">{title}</h3>
          <p className="text-slate-600 dark:text-slate-300">
            {t("Successful: {{ok}}, not possible: {{failed}}", { ok: rows.length - failed, failed })}
          </p>
        </div>
        <Button variant="ghost" onClick={onClose}>{t("Close")}</Button>
      </div>
      <ul className="divide-y divide-slate-200 dark:divide-slate-800">
        {rows.map((r) => (
          <li key={r.id} className="flex flex-wrap justify-between gap-x-4 py-1.5">
            <span className="font-medium">{r.name}</span>
            <span className={r.ok ? "text-emerald-700 dark:text-emerald-400" : "text-red-700 dark:text-red-400"}>{r.text}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
