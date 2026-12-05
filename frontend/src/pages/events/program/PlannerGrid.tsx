// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Grid of one plan day: a time axis from `day.start` to `day.end`, the lane "Plenary (all rooms)"
 *  and one column per room. Plenary items span the plenary lane and all room columns. Cards that
 *  overlap in one lane (or plenary cards among themselves) share its width side by side (`laneColumns`). Lanes are
 *  drop targets of the surrounding `DndContext` (in `EventProgram`); placed cards can be dragged
 *  with the pointer and the keyboard. Items in `ghostIds` (the suggestion preview) are drawn dashed. */
import type { CSSProperties, ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { useDraggable, useDroppable } from "@dnd-kit/core";
import { TriangleAlert } from "lucide-react";
import type { PlanDay, PlanItem, PlanWarning, Room, Track } from "../../../api/types";
import { TRACK_SWATCH, type TrackColor } from "../../../lib/contributions";
import { localized } from "../../../lib/i18nFields";
import {
  PX_PER_MINUTE, fromMinutes, itemsOfDay, laneColumns, toMinutes, warningLabelKey, type LaneSlot,
} from "../../../lib/planner";
import { displayRange, laneId, sortByStart } from "./applyMove";

/** Draggable id of an item (cards and the unscheduled list share it; an item is only in one). */
export const dragId = (itemId: number) => `item-${itemId}`;

export const planItemTitle = (item: Pick<PlanItem, "title_de" | "title_en">, lang: string) =>
  localized(item.title_de, item.title_en, lang);

export function timeRange(item: PlanItem): string {
  if (item.start_time === null) return "";
  return `${item.start_time}–${fromMinutes(toMinutes(item.start_time) + item.duration_minutes)}`;
}

/** Texts of an item's warnings (with the person for person overlaps). */
export function warningTexts(warnings: PlanWarning[], t: (key: string) => string): string[] {
  return warnings.map((w) => (w.person ? `${t(warningLabelKey(w.code))}: ${w.person}` : t(warningLabelKey(w.code))));
}

const TIME_AXIS = "4rem";
const PLENARY_LANE = "7rem";
const ROOM_LANE = "minmax(10rem, 1fr)";

export interface PlannerGridProps {
  day: PlanDay;
  rooms: Room[];
  tracks: Track[];
  items: PlanItem[];
  warnings: Map<number, PlanWarning[]>;
  /** Opens the dialog "Schedule…" (Task 9). */
  onOpenPlace: (item: PlanItem) => void;
  /** Ids of proposed items (the suggestion preview, Task 10): drawn dashed; `items` already holds their proposed places. */
  ghostIds?: ReadonlySet<number>;
  /** No dragging and no buttons (read-only event). */
  disabled?: boolean;
  /** A move is being saved: no dragging, buttons stay. */
  busy?: boolean;
  /** Item being dragged (dimmed in place; the drag overlay shows it moving). */
  activeId?: number | null;
}

export function PlannerGrid({
  day, rooms, tracks, items, warnings, onOpenPlace, ghostIds, disabled = false, busy = false, activeId = null,
}: PlannerGridProps) {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const dayStart = toMinutes(day.start);
  const dayEnd = toMinutes(day.end);
  const height = (dayEnd - dayStart) * PX_PER_MINUTE;
  const { plenary, byRoom } = itemsOfDay(items, day.date);
  const trackById = new Map(tracks.map((tr) => [tr.id, tr]));
  const columns = `${TIME_AXIS} ${PLENARY_LANE} ${rooms.map(() => ROOM_LANE).join(" ")}`.trim();
  const hours: number[] = [];
  for (let m = Math.ceil(dayStart / 60) * 60; m <= dayEnd; m += 60) hours.push(m);

  // Cards that overlap in one lane are drawn side by side (by their drawn position, see `displayRange`).
  const drawn = (item: PlanItem): [number, number] => {
    const { top, height } = displayRange(item, day);
    return [top, top + height];
  };
  const slots = new Map<number, LaneSlot>([
    ...laneColumns(plenary, drawn),
    ...[...byRoom.values()].flatMap((list) => [...laneColumns(list, drawn)]),
  ]);

  const card = (item: PlanItem) => (
    <PlanCard key={item.id} item={item} day={day} lang={lang} slot={slots.get(item.id) ?? FULL_WIDTH}
              color={item.track === null ? undefined : trackById.get(item.track)?.color}
              warnings={warnings.get(item.id) ?? []} onOpenPlace={onOpenPlace}
              ghost={ghostIds?.has(item.id) ?? false} disabled={disabled || (ghostIds?.has(item.id) ?? false)}
              dragDisabled={busy}
              dimmed={activeId === item.id} />
  );

  return (
    <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
      <div className="grid min-w-max" style={{ gridTemplateColumns: columns }}>
        <div className="border-b border-slate-200 dark:border-slate-800" />
        <div className="border-b border-l border-slate-200 bg-slate-50 px-2 py-2 text-xs font-semibold text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
          {t("Plenary (all rooms)")}
        </div>
        {rooms.map((room) => (
          <div key={room.id} className="border-b border-l border-slate-200 px-2 py-2 text-sm font-semibold dark:border-slate-800">
            {localized(room.name_de, room.name_en, lang)}
          </div>
        ))}
      </div>
      <div className="relative grid min-w-max" style={{ gridTemplateColumns: columns, height }}>
        <div aria-hidden className="pointer-events-none absolute inset-0">
          {hours.map((m) => (
            <div key={m} className="absolute inset-x-0 border-t border-slate-100 dark:border-slate-800/70"
                 style={{ top: (m - dayStart) * PX_PER_MINUTE }}>
              <span className="absolute left-2 top-0.5 text-xs text-slate-500">{fromMinutes(m)}</span>
            </div>
          ))}
        </div>
        <div />
        <Lane id={laneId(null)} label={t("Plenary (all rooms)")} plenary />
        {rooms.map((room) => (
          <Lane key={room.id} id={laneId(room.id)} label={localized(room.name_de, room.name_en, lang)}>
            {sortByStart(byRoom.get(room.id) ?? []).map(card)}
          </Lane>
        ))}
        {/* Plenary items span the plenary lane and all rooms; room cards lie above them. */}
        <div className="pointer-events-none absolute inset-y-0 right-0 z-[5]" style={{ left: TIME_AXIS }}>
          {sortByStart(plenary).map(card)}
        </div>
      </div>
    </div>
  );
}

function Lane({ id, label, plenary = false, children }: {
  id: string; label: string; plenary?: boolean; children?: ReactNode;
}) {
  const { setNodeRef, isOver } = useDroppable({ id });
  return (
    <div ref={setNodeRef} role="group" aria-label={label}
         className={`relative border-l border-slate-200 dark:border-slate-800 ${
           plenary ? "bg-slate-50/70 dark:bg-slate-900/50" : ""} ${isOver ? "bg-brand-50/60 dark:bg-brand-950/30" : ""}`}>
      {children}
    </div>
  );
}

const FULL_WIDTH: LaneSlot = { column: 0, columns: 1 };
const CARD_GAP_PX = 4;

function PlanCard({ item, day, lang, slot, color, warnings, onOpenPlace, ghost, disabled, dragDisabled, dimmed }: {
  item: PlanItem; day: PlanDay; lang: string; slot: LaneSlot; color?: string; warnings: PlanWarning[];
  onOpenPlace: (item: PlanItem) => void; ghost: boolean; disabled: boolean; dragDisabled: boolean; dimmed: boolean;
}) {
  const { t } = useTranslation();
  const { attributes, listeners, setNodeRef, setActivatorNodeRef } = useDraggable({
    id: dragId(item.id),
    data: { item },
    disabled: disabled || dragDisabled,
    attributes: { roleDescription: t("movable item") },
  });
  const { top, height } = displayRange(item, day);
  const style: CSSProperties = {
    top,
    height,
    left: `calc(${(slot.column * 100) / slot.columns}% + ${CARD_GAP_PX}px)`,
    width: `calc(${100 / slot.columns}% - ${2 * CARD_GAP_PX}px)`,
  };
  const texts = warningTexts(warnings, t);
  const title = planItemTitle(item, lang);
  // Side by side the card is narrow: the "Schedule…" button wraps below the text instead of squeezing it.
  const narrow = slot.columns > 1;
  return (
    <div ref={setNodeRef} style={style}
         className={`pointer-events-auto absolute z-10 flex overflow-hidden rounded-md border text-xs shadow-sm ${
           narrow ? "flex-wrap content-start" : ""} ${
           item.kind === "break"
             ? "border-slate-300 bg-slate-100 dark:border-slate-700 dark:bg-slate-800"
             : "border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-950"} ${
           ghost ? "border-dashed opacity-80" : ""} ${dimmed ? "opacity-40" : ""}`}>
      <span aria-hidden className={`w-1.5 shrink-0 ${color ? TRACK_SWATCH[color as TrackColor] ?? "bg-slate-400" : "bg-transparent"}`} />
      <div ref={setActivatorNodeRef} id={`plan-item-${item.id}`} {...attributes} {...listeners} tabIndex={0}
           aria-label={[title, timeRange(item), ...texts].join(", ")}
           className={`${narrow ? "min-w-[4.5rem]" : "min-w-0"} flex-1 px-1.5 py-0.5 text-left focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-brand-600 ${
             disabled ? "" : "cursor-grab touch-none"}`}>
        <div className="flex items-start gap-1">
          {texts.length > 0 && (
            <span title={texts.join("\n")} className="mt-px shrink-0 text-amber-600 dark:text-amber-400">
              <TriangleAlert aria-hidden className="h-3.5 w-3.5" />
              <span className="sr-only">{texts.join(". ")}</span>
            </span>
          )}
          <span className="font-semibold leading-tight">{title}</span>
        </div>
        <div className="text-slate-600 dark:text-slate-400">{timeRange(item)}</div>
        {item.contributors.length > 0 && (
          <div className="truncate text-slate-600 dark:text-slate-400">
            {item.contributors.map((c) => c.name).join(", ")}
          </div>
        )}
      </div>
      {!disabled && (
        <button type="button" onClick={() => onOpenPlace(item)}
                className="self-start whitespace-nowrap px-1.5 py-0.5 text-xs text-brand-700 hover:underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600 dark:text-brand-300">
          {t("Schedule…")}
        </button>
      )}
    </div>
  );
}

/** Look of a card while it is dragged (inside `DragOverlay`). */
export function DragPreview({ item, lang }: { item: PlanItem; lang: string }) {
  return (
    <div className="h-full overflow-hidden rounded-md border border-brand-400 bg-white px-1.5 py-0.5 text-xs shadow-lg dark:bg-slate-950">
      <div className="font-semibold leading-tight">{planItemTitle(item, lang)}</div>
      {item.start_time !== null && <div className="text-slate-600 dark:text-slate-400">{timeRange(item)}</div>}
    </div>
  );
}
