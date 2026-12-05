// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Collapsible bar "Warnings (n)". Warnings never block; a click on an item shows it
 *  (switches the day tab and focuses the card). */
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ChevronDown, ChevronRight, TriangleAlert } from "lucide-react";
import type { PlanItem, PlanWarning } from "../../../api/types";
import { warningLabelKey } from "../../../lib/planner";
import { planItemTitle } from "./PlannerGrid";

export function WarningsBar({ warnings, items, onShow }: {
  warnings: PlanWarning[];
  items: PlanItem[];
  onShow: (item: PlanItem) => void;
}) {
  const { t, i18n } = useTranslation();
  const [open, setOpen] = useState(false);
  if (warnings.length === 0) return null;
  const byId = new Map(items.map((i) => [i.id, i]));
  return (
    <section className="rounded-lg border border-amber-200 bg-amber-50 text-sm text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/30 dark:text-amber-100">
      <button type="button" aria-expanded={open} onClick={() => setOpen(!open)}
              className="flex w-full items-center gap-2 px-3 py-2 text-left font-semibold focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600">
        {open ? <ChevronDown aria-hidden className="h-4 w-4" /> : <ChevronRight aria-hidden className="h-4 w-4" />}
        <TriangleAlert aria-hidden className="h-4 w-4" />
        {t("Warnings ({{count}})", { count: warnings.length })}
      </button>
      {open && (
        <ul className="space-y-1 border-t border-amber-200 px-3 py-2 dark:border-amber-900/60">
          {warnings.map((w, index) => (
            <li key={`${w.code}-${w.items.join("-")}-${index}`} className="flex flex-wrap items-baseline gap-x-2">
              <span>{t(warningLabelKey(w.code))}{w.person ? `: ${w.person}` : ""}</span>
              {w.items.map((id) => {
                const item = byId.get(id);
                if (!item) return null;
                return (
                  <button key={id} type="button" onClick={() => onShow(item)}
                          className="underline hover:no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600">
                    {planItemTitle(item, i18n.language)}
                  </button>
                );
              })}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
