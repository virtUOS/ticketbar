// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** "Not scheduled yet": accepted sessions and breaks without a place, with a track filter.
 *  Entries can be dragged onto the grid with the pointer only; the keyboard way is the
 *  button "Schedule…" (dialog, Task 9). */
import type { PointerEventHandler } from "react";
import { useTranslation } from "react-i18next";
import { useDraggable } from "@dnd-kit/core";
import type { PlanItem, Track } from "../../../api/types";
import { Badge, Card, Select } from "../../../components/ui";
import { localized } from "../../../lib/i18nFields";
import { unscheduledItems, type TrackFilter } from "./applyMove";
import { dragId, planItemTitle } from "./PlannerGrid";

export const unscheduledId = (itemId: number) => `unscheduled-item-${itemId}`;

export function UnscheduledList({ items, tracks, filter, onFilter, onOpenPlace, disabled, busy = false }: {
  items: PlanItem[];
  tracks: Track[];
  filter: TrackFilter;
  onFilter: (filter: TrackFilter) => void;
  onOpenPlace: (item: PlanItem) => void;
  disabled: boolean;
  /** A move is being saved: no dragging, buttons stay. */
  busy?: boolean;
}) {
  const { t, i18n } = useTranslation();
  const shown = unscheduledItems(items, filter);
  return (
    <Card>
      <h2 className="text-base font-semibold">{t("Not scheduled yet")}</h2>
      {tracks.length > 0 && (
        <label className="mt-2 block text-sm">
          <span className="text-slate-600 dark:text-slate-300">{t("Track")}</span>
          <Select className="mt-1 w-full" value={String(filter)}
                  onChange={(e) => {
                    const v = e.target.value;
                    onFilter(v === "all" || v === "none" ? v : Number(v));
                  }}>
            <option value="all">{t("All")}</option>
            <option value="none">{t("No track")}</option>
            {tracks.map((tr) => (
              <option key={tr.id} value={tr.id}>{localized(tr.name_de, tr.name_en, i18n.language)}</option>
            ))}
          </Select>
        </label>
      )}
      {shown.length === 0 ? (
        <p className="mt-3 text-sm text-slate-500">{t("Everything is scheduled.")}</p>
      ) : (
        <ul className="mt-3 space-y-2">
          {shown.map((item) => (
            <Entry key={item.id} item={item} onOpenPlace={onOpenPlace} disabled={disabled} busy={busy} />
          ))}
        </ul>
      )}
    </Card>
  );
}

function Entry({ item, onOpenPlace, disabled, busy }: {
  item: PlanItem; onOpenPlace: (item: PlanItem) => void; disabled: boolean; busy: boolean;
}) {
  const { t, i18n } = useTranslation();
  const { listeners, setNodeRef } = useDraggable({ id: dragId(item.id), data: { item }, disabled: disabled || busy });
  // Pointer only (decision 4): the keyboard listener is left out on purpose.
  const onPointerDown = listeners?.onPointerDown as PointerEventHandler<HTMLLIElement> | undefined;
  return (
    <li ref={setNodeRef} id={unscheduledId(item.id)} tabIndex={-1}
        onPointerDown={onPointerDown}
        className={`flex items-start justify-between gap-2 rounded-lg border border-slate-200 p-2 text-sm dark:border-slate-700 ${
          disabled ? "" : "cursor-grab"}`}>
      <div className="min-w-0">
        <div className="font-medium">{planItemTitle(item, i18n.language)}</div>
        <div className="mt-0.5 flex flex-wrap items-center gap-1 text-xs text-slate-600 dark:text-slate-400">
          {item.kind === "break" && <Badge>{t("Break")}</Badge>}
          <span>{t("{{minutes}} min", { minutes: item.duration_minutes })}</span>
        </div>
      </div>
      {!disabled && (
        <button type="button" onClick={() => onOpenPlace(item)}
                className="shrink-0 whitespace-nowrap text-xs text-brand-700 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 dark:text-brand-300">
          {t("Schedule…")}
        </button>
      )}
    </li>
  );
}
