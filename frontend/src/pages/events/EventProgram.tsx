// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

/** Event tab "Programm": the program planner. One grid per plan day (rooms as columns plus the
 *  plenary lane), dragging with pointer and keyboard, warnings (never blocking) and the list of
 *  accepted items not scheduled yet. Every move sends the item's `version`; on `stale` the plan
 *  is reloaded and the page says so. */
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  DndContext, DragOverlay, KeyboardSensor, PointerSensor, useSensor, useSensors,
  type Active, type Announcements, type CollisionDetection, type DragEndEvent, type DragStartEvent,
  type KeyboardCoordinateGetter, type Over,
} from "@dnd-kit/core";
import { getPlan, patchPlan, placeItem } from "../../api/manage";
import type { ItemKind, PlacementInput, Plan, PlanDay, PlanItem } from "../../api/types";
import { Button, EmptyState, ErrorNote, PageHeader, Segmented, Select } from "../../components/ui";
import { localized } from "../../lib/i18nFields";
import { warningsByItem } from "../../lib/planner";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";
import {
  applyMove, dropPlacement, keyboardMove, laneId, parseLane, pickLane, samePlacement, type TrackFilter,
} from "./program/applyMove";
import { NewItemDialog } from "./program/NewItemDialog";
import { PlaceDialog } from "./program/PlaceDialog";
import { DragPreview, PlannerGrid, planItemTitle } from "./program/PlannerGrid";
import { RoomsTracksDialog } from "./program/RoomsTracksDialog";
import { UnscheduledList, unscheduledId } from "./program/UnscheduledList";
import { WarningsBar } from "./program/WarningsBar";

const SNAP_OPTIONS = [5, 10, 15];
const ARROWS = ["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];

const activeItem = (active: Active | null): PlanItem | undefined =>
  (active?.data.current as { item?: PlanItem } | undefined)?.item;

/** Lane under the pointer, or under the left edge for plenary cards and keyboard drags (`pickLane`). */
const laneCollision: CollisionDetection = ({ active, collisionRect, droppableRects, droppableContainers, pointerCoordinates }) => {
  const item = activeItem(active);
  if (!item) return [];
  const lanes = droppableContainers.flatMap((container) => {
    const rect = droppableRects.get(container.id);
    return rect ? [{ id: String(container.id), left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom }] : [];
  });
  const id = pickLane(lanes, item, collisionRect, pointerCoordinates);
  const container = id === null ? undefined : droppableContainers.find((c) => String(c.id) === id);
  return container ? [{ id: container.id, data: { droppableContainer: container, value: 0 } }] : [];
};

function dayLabel(date: string, lang: string): string {
  return new Intl.DateTimeFormat(lang, { weekday: "short", day: "2-digit", month: "2-digit", timeZone: "UTC" })
    .format(new Date(`${date}T00:00:00Z`));
}

export function EventProgram() {
  const { t, i18n } = useTranslation();
  const lang = i18n.language;
  const { event, readOnly } = useEventContext();
  const loaded = useApi(() => getPlan(event.id), [event.id]);
  const [plan, setPlan] = useState<Plan | null>(null);
  useEffect(() => { setPlan(loaded.data); }, [loaded.data]);
  const [dayDate, setDayDate] = useState<string | null>(null);
  const [trackFilter, setTrackFilter] = useState<TrackFilter>("all");
  const [moveError, setMoveError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const busyRef = useRef(false);
  const [dragging, setDragging] = useState<PlanItem | null>(null);
  const keyboardDrag = useRef(false);
  const lastAnnounced = useRef("");
  const [focusId, setFocusId] = useState<string | null>(null);
  const [placing, setPlacing] = useState<PlanItem | null>(null);
  const [newKind, setNewKind] = useState<ItemKind | null>(null);
  const [roomsOpen, setRoomsOpen] = useState(false);

  // The active day falls back to the first one (e.g. after a reload removed it).
  const day: PlanDay | undefined = plan?.days.find((d) => d.date === dayDate) ?? plan?.days[0];
  const step = plan?.snap_minutes ?? 15;
  const warnings = useMemo(() => warningsByItem(plan?.warnings ?? []), [plan]);

  useEffect(() => {
    if (!focusId) return;
    const el = document.getElementById(focusId);
    if (el) {
      el.focus();
      el.scrollIntoView({ block: "nearest" });
    }
    setFocusId(null);
  }, [focusId, plan, day?.date]);

  // The keyboard coordinate getter is created once; it reads the current grid through this ref.
  const grid = useRef({ day, step, rooms: plan?.rooms ?? [] });
  grid.current = { day, step, rooms: plan?.rooms ?? [] };
  const coordinateGetter = useCallback<KeyboardCoordinateGetter>((event, { context, currentCoordinates }) => {
    if (!ARROWS.includes(event.code)) return undefined;
    event.preventDefault();
    const { day: d, step: s, rooms } = grid.current;
    const item = activeItem(context.active);
    if (!d || !item || !context.collisionRect) return currentCoordinates;
    const lanes = [laneId(null), ...rooms.map((r) => laneId(r.id))].flatMap((id) => {
      const rect = context.droppableRects.get(id);
      return rect ? [{ id, left: rect.left, top: rect.top }] : [];
    });
    const move = keyboardMove({
      key: event.code, rect: context.collisionRect, lanes, day: d, step: s,
      duration: item.duration_minutes, isBreak: item.kind === "break",
    });
    return move ? { x: currentCoordinates.x + move.dx, y: currentCoordinates.y + move.dy } : currentCoordinates;
  }, []);
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 5 } }),
    useSensor(KeyboardSensor, { coordinateGetter }),
  );

  /** Placement a drop over `over` would give (null outside the grid). */
  function placementOf(active: Active, over: Over | null): PlacementInput | null {
    const item = activeItem(active);
    const lane = over ? parseLane(String(over.id)) : null;
    const translated = active.rect.current.translated;
    if (!item || !lane || !over || !translated || !day) return null;
    return dropPlacement(item, lane, translated.top - over.rect.top, day, step);
  }

  function placeText(placement: PlacementInput): string {
    const room = plan?.rooms.find((r) => r.id === placement.room);
    const where = placement.plenary || !room ? t("Plenary (all rooms)") : localized(room.name_de, room.name_en, lang);
    return t("{{where}}, {{time}}", { where, time: placement.start_time });
  }

  async function move(item: PlanItem, placement: PlacementInput, focusAfter: boolean) {
    if (busyRef.current || samePlacement(item, placement)) return;
    busyRef.current = true;
    setBusy(true);
    const result = await applyMove(event.id, item.id, placement, { placeItem, getPlan });
    if (result.plan) setPlan(result.plan);
    setMoveError(result.error ?? null);
    busyRef.current = false;
    setBusy(false);
    if (focusAfter) setFocusId(`plan-item-${item.id}`);
  }

  function onDragStart({ active, activatorEvent }: DragStartEvent) {
    setDragging(activeItem(active) ?? null);
    keyboardDrag.current = activatorEvent instanceof KeyboardEvent;
  }

  function onDragEnd({ active, over }: DragEndEvent) {
    setDragging(null);
    const item = activeItem(active);
    const placement = placementOf(active, over);
    if (item && placement) void move(item, placement, keyboardDrag.current);
  }

  /** Where the dragged item would land; said only when it changed (time steps within a lane
   *  fire `onDragMove` only, lane changes `onDragOver`). */
  function announcePosition(active: Active, over: Over | null): string | undefined {
    const item = activeItem(active);
    if (!item) return undefined;
    const placement = placementOf(active, over);
    const text = placement
      ? t("{{title}}: {{place}}.", { title: planItemTitle(item, lang), place: placeText(placement) })
      : t("{{title}} is outside the grid.", { title: planItemTitle(item, lang) });
    if (text === lastAnnounced.current) return undefined;
    lastAnnounced.current = text;
    return text;
  }

  const announcements: Announcements = {
    onDragStart: ({ active }) => {
      const item = activeItem(active);
      lastAnnounced.current = "";
      return item ? t("Picked up {{title}}.", { title: planItemTitle(item, lang) }) : undefined;
    },
    onDragMove: ({ active, over }) => announcePosition(active, over),
    onDragOver: ({ active, over }) => announcePosition(active, over),
    onDragEnd: ({ active, over }) => {
      const item = activeItem(active);
      const placement = placementOf(active, over);
      if (!item) return undefined;
      return placement
        ? t("{{title}} dropped: {{place}}.", { title: planItemTitle(item, lang), place: placeText(placement) })
        : t("{{title}} was not moved.", { title: planItemTitle(item, lang) });
    },
    onDragCancel: ({ active }) => {
      const item = activeItem(active);
      return item ? t("Moving {{title}} was cancelled.", { title: planItemTitle(item, lang) }) : undefined;
    },
  };

  /** Result of a dialog that changed the plan (`error` when only part of it worked). */
  function dialogDone({ plan: next, error }: { plan?: Plan; error?: unknown }, focusItem?: number) {
    if (next) setPlan(next);
    setMoveError(error ?? null);
    if (focusItem !== undefined && next) setFocusId(`plan-item-${focusItem}`);
  }

  async function changeSnap(minutes: number) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      setPlan(await patchPlan(event.id, { snap_minutes: minutes }));
      setMoveError(null);
    } catch (error) {
      setMoveError(error);
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  function show(item: PlanItem) {
    if (item.date && item.start_time) {
      setDayDate(item.date);
      setFocusId(`plan-item-${item.id}`);
    } else {
      setTrackFilter("all");
      setFocusId(unscheduledId(item.id));
    }
  }

  const header = (
    <PageHeader
      title={t("Program")}
      intro={t("Schedule accepted sessions and breaks. Drag them or move them with the keyboard; conflicts are flagged, never blocked.")}
      // Task 10: suggestion, publish, notify speakers.
      actions={plan && (
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <span>{t("Grid")}</span>
            <Select value={plan.snap_minutes} disabled={readOnly || busy} className="!w-auto"
                    onChange={(e) => void changeSnap(Number(e.target.value))}>
              {SNAP_OPTIONS.map((m) => <option key={m} value={m}>{t("{{count}} minutes", { count: m })}</option>)}
            </Select>
          </label>
          <Button disabled={readOnly || busy || plan.days.length === 0} onClick={() => setNewKind("break")}>{t("Add break")}</Button>
          <Button disabled={readOnly || busy} onClick={() => setNewKind("session")}>{t("New session")}</Button>
          <Button disabled={readOnly || busy} onClick={() => setRoomsOpen(true)}>{t("Rooms & tracks")}</Button>
        </div>
      )}
    />
  );

  if (loaded.error && !plan) return <>{header}<ErrorNote error={loaded.error} /></>;
  if (!plan) return <>{header}<p className="text-sm text-slate-500">{t("Loading…")}</p></>;

  // While a move is saved, dragging is off (`busy`; `busyRef` guards too), so no move sends an old version.
  const disabled = readOnly;
  return (
    <>
      {header}
      <div className="space-y-4" aria-busy={busy}>
        <ErrorNote error={moveError} />
        <WarningsBar warnings={plan.warnings} items={plan.items} onShow={show} />
        <DndContext sensors={sensors} collisionDetection={laneCollision}
                    onDragStart={onDragStart} onDragEnd={onDragEnd} onDragCancel={() => setDragging(null)}
                    accessibility={{
                      announcements,
                      screenReaderInstructions: {
                        draggable: t("To move a scheduled item, press space or enter, change time and room with the arrow keys, then press space or enter to drop it or escape to cancel."),
                      },
                    }}>
          <div className="flex flex-col gap-4 lg:flex-row lg:items-start">
            <div className="min-w-0 flex-1 space-y-3">
              {plan.days.length === 0 ? (
                <EmptyState>{t("The event has no days yet. Add them in the overview first.")}</EmptyState>
              ) : (
                <>
                  {plan.days.length > 1 && day && (
                    <Segmented label={t("Day")} value={day.date} onChange={setDayDate}
                               options={plan.days.map((d) => ({ value: d.date, label: dayLabel(d.date, lang) }))} />
                  )}
                  {plan.rooms.length === 0 && (
                    <p className="text-sm text-slate-600 dark:text-slate-300">
                      {t("There are no rooms yet; items can be planned in the plenary lane.")}
                    </p>
                  )}
                  {day && (
                    <PlannerGrid day={day} rooms={plan.rooms} tracks={plan.tracks} items={plan.items}
                                 warnings={warnings} onOpenPlace={setPlacing} disabled={disabled} busy={busy}
                                 activeId={dragging?.id ?? null} />
                  )}
                </>
              )}
            </div>
            <aside className="w-full shrink-0 lg:w-72">
              <UnscheduledList items={plan.items} tracks={plan.tracks} filter={trackFilter} onFilter={setTrackFilter}
                               onOpenPlace={setPlacing} disabled={disabled || plan.days.length === 0} busy={busy} />
            </aside>
          </div>
          <DragOverlay dropAnimation={null}>
            {dragging ? <DragPreview item={dragging} lang={lang} /> : null}
          </DragOverlay>
        </DndContext>
        {placing && (
          <PlaceDialog eventId={event.id} item={placing} plan={plan}
                       onDone={(result) => dialogDone(result, placing.id)} onClose={() => setPlacing(null)} />
        )}
        {newKind && (
          <NewItemDialog eventId={event.id} kind={newKind} plan={plan}
                         onDone={(result) => dialogDone(result)} onClose={() => setNewKind(null)} />
        )}
        {roomsOpen && (
          <RoomsTracksDialog eventId={event.id} plan={plan} onPlan={setPlan} onClose={() => setRoomsOpen(false)} />
        )}
      </div>
    </>
  );
}
