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
import {
  applySuggestion, getPlan, getSuggestion, notifySchedule, patchPlan, placeItem, publishProgram,
} from "../../api/manage";
import { ApiError } from "../../api/client";
import type { ItemKind, PlacementInput, Plan, PlanDay, PlanItem, Suggestion } from "../../api/types";
import { useConfirm } from "../../components/ConfirmProvider";
import { Badge, Button, EmptyState, ErrorNote, PageHeader, Segmented, Select } from "../../components/ui";
import { localized } from "../../lib/i18nFields";
import { warningsByItem } from "../../lib/planner";
import { mergePreview } from "../../lib/suggestionPreview";
import { useApi } from "../../lib/useApi";
import { useEventContext } from "./EventEditor";
import {
  applyMove, dropPlacement, homeShift, keyboardMove, laneId, parseLane, pickLane, samePlacement, type TrackFilter,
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

type LaneRects = Map<string | number, { left: number }>;

/** The dragged card's `homeShift`, taken once per drag: the first call measures it (at the drag's
 *  start the card's initial rect and the lanes' rects are measured alike), later calls reuse it,
 *  because dnd-kit keeps the lanes' rects up to date while the grid scrolls but not the initial rect. */
function shiftOf(cache: { current: number | null }, active: Active | null, rects: LaneRects, fallbackLeft: number): number {
  const item = activeItem(active);
  if (cache.current === null && item) {
    cache.current = homeShift(item, active?.rect.current.initial?.left ?? fallbackLeft,
                              (laneKey) => rects.get(laneKey)?.left);
  }
  return cache.current ?? 0;
}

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
  const dragShift = useRef<number | null>(null);
  const lastAnnounced = useRef("");
  const [focusId, setFocusId] = useState<string | null>(null);
  const [placing, setPlacing] = useState<PlanItem | null>(null);
  const [newKind, setNewKind] = useState<ItemKind | null>(null);
  const [roomsOpen, setRoomsOpen] = useState(false);
  const confirm = useConfirm();
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // The active day falls back to the first one (e.g. after a reload removed it).
  const day: PlanDay | undefined = plan?.days.find((d) => d.date === dayDate) ?? plan?.days[0];
  const step = plan?.snap_minutes ?? 15;
  const warnings = useMemo(() => warningsByItem(plan?.warnings ?? []), [plan]);
  const preview = useMemo(() => (plan && suggestion ? mergePreview(plan, suggestion) : undefined), [plan, suggestion]);
  const shownItems = preview?.items ?? plan?.items ?? [];

  useEffect(() => {
    if (!focusId) return;
    const el = document.getElementById(focusId);
    if (el) {
      el.focus();
      el.scrollIntoView({ block: "nearest" });
    }
    setFocusId(null);
  }, [focusId, plan, day?.date]);

  /** Lane under the pointer, or under the left edge for plenary cards and keyboard drags (`pickLane`). */
  const laneCollision = useCallback<CollisionDetection>(({ active, collisionRect, droppableRects, droppableContainers, pointerCoordinates }) => {
    const item = activeItem(active);
    if (!item) return [];
    const lanes = droppableContainers.flatMap((container) => {
      const rect = droppableRects.get(container.id);
      return rect ? [{ id: String(container.id), left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom }] : [];
    });
    const shift = shiftOf(dragShift, active, droppableRects, collisionRect.left);
    const id = pickLane(lanes, item, collisionRect, pointerCoordinates, shift);
    const container = id === null ? undefined : droppableContainers.find((c) => String(c.id) === id);
    return container ? [{ id: container.id, data: { droppableContainer: container, value: 0 } }] : [];
  }, []);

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
    const shift = shiftOf(dragShift, context.active, context.droppableRects, context.collisionRect.left);
    const rect = { left: context.collisionRect.left - shift, top: context.collisionRect.top };
    const move = keyboardMove({
      key: event.code, rect, lanes, day: d, step: s,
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
    dragShift.current = null;
    keyboardDrag.current = activatorEvent instanceof KeyboardEvent;
  }

  function onDragEnd({ active, over }: DragEndEvent) {
    setDragging(null);
    dragShift.current = null;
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

  /** Runs one request that blocks the page (like a move); `busyRef` keeps two from running at once. */
  async function exclusive(action: () => Promise<void>) {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    try {
      await action();
    } catch (error) {
      setMoveError(error);
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  const suggest = () => exclusive(async () => {
    setNotice(null);
    setMoveError(null);
    const next = await getSuggestion(event.id);
    setSuggestion(next);
    const first = next.placements[0];
    if (first) setDayDate(first.date);
  });

  /** All or nothing: on `stale` nothing was placed, so the plan is reloaded and the preview dropped.
   *  On any other error nothing was placed either; the preview is dropped and the error shown. */
  const applyPreview = () => exclusive(async () => {
    if (!suggestion) return;
    setNotice(null);
    try {
      setPlan(await applySuggestion(event.id, suggestion.placements));
      setSuggestion(null);
      setMoveError(null);
    } catch (error) {
      setSuggestion(null);
      if (!(error instanceof ApiError && error.code === "stale")) throw error;
      try {
        setPlan(await getPlan(event.id));
      } catch (reloadError) {
        setMoveError(reloadError);
        return;
      }
      setMoveError(t("The plan changed in the meantime, so no suggestion was applied. The plan was reloaded; please ask for a new suggestion."));
    }
  });

  const discardPreview = () => { setSuggestion(null); setMoveError(null); };

  const togglePublished = (next: boolean) => exclusive(async () => {
    const ok = await confirm({
      title: next ? t("Publish the program?") : t("Withdraw the publication?"),
      body: next
        ? t("The public view of the program comes with a later update. Until then, publishing only marks the program as ready.")
        : t("The program is marked as not published again. The public view comes with a later update."),
      confirmLabel: next ? t("Publish program") : t("Withdraw publication"),
    });
    if (!ok) return;
    setNotice(null);
    setPlan(await publishProgram(event.id, next));
    setMoveError(null);
  });

  const informSpeakers = (count: number) => exclusive(async () => {
    const ok = await confirm({
      title: t("Inform speakers about their times?"),
      body: t("{{count}} e-mails with the current times will be sent.", { count }),
      confirmLabel: t("Send e-mails"),
    });
    if (!ok) return;
    const { sent } = await notifySchedule(event.id);
    setNotice(t("{{count}} e-mails sent", { count: sent }));
    setMoveError(null);
    setPlan(await getPlan(event.id));
  });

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
      actions={plan && (
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
            <span>{t("Grid")}</span>
            <Select value={plan.snap_minutes} disabled={readOnly || busy || suggestion !== null} className="!w-auto"
                    onChange={(e) => void changeSnap(Number(e.target.value))}>
              {SNAP_OPTIONS.map((m) => <option key={m} value={m}>{t("{{count}} minutes", { count: m })}</option>)}
            </Select>
          </label>
          <Button disabled={readOnly || busy || suggestion !== null || plan.days.length === 0} onClick={() => setNewKind("break")}>{t("Add break")}</Button>
          <Button disabled={readOnly || busy || suggestion !== null} onClick={() => setNewKind("session")}>{t("New session")}</Button>
          <Button disabled={readOnly || busy || suggestion !== null} onClick={() => setRoomsOpen(true)}>{t("Rooms & tracks")}</Button>
          <Button disabled={readOnly || busy || suggestion !== null || plan.days.length === 0 || plan.rooms.length === 0}
                  onClick={() => void suggest()}>{t("Suggest a schedule")}</Button>
          <Badge tone={plan.published ? "ok" : "muted"}>{plan.published ? t("Published") : t("Not published")}</Badge>
          <Button disabled={readOnly || busy} onClick={() => void togglePublished(!plan.published)}>
            {plan.published ? t("Withdraw publication") : t("Publish program")}
          </Button>
          <Button disabled={readOnly || busy || plan.pending_schedule_notifications === 0}
                  onClick={() => void informSpeakers(plan.pending_schedule_notifications)}>
            {t("Inform speakers about times ({{count}})", { count: plan.pending_schedule_notifications })}
          </Button>
        </div>
      )}
    />
  );

  if (loaded.error && !plan) return <>{header}<ErrorNote error={loaded.error} /></>;
  if (!plan) return <>{header}<p className="text-sm text-slate-500">{t("Loading…")}</p></>;

  // While a move is saved, dragging is off (`busy`; `busyRef` guards too), so no move sends an old version.
  const disabled = readOnly || preview !== undefined;
  const unplacedTitles = (suggestion?.unplaced ?? []).map((id) => {
    const item = plan.items.find((i) => i.id === id);
    return item ? planItemTitle(item, lang) : String(id);
  });
  return (
    <>
      {header}
      <div className="space-y-4" aria-busy={busy}>
        <ErrorNote error={moveError} />
        {notice && <p role="status" className="rounded-lg bg-emerald-50 p-3 text-sm text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200">{notice}</p>}
        {suggestion && (
          <div role="status" className="space-y-2 rounded-lg border border-dashed border-brand-400 p-3 text-sm">
            <p>{t("{{count}} placements suggested. The dashed cards show where they would go; nothing is saved yet.", { count: suggestion.placements.length })}</p>
            {unplacedTitles.length > 0 && <p>{t("Does not fit: {{titles}}", { titles: unplacedTitles.join(", ") })}</p>}
            <div className="flex gap-2">
              <Button disabled={busy || suggestion.placements.length === 0} onClick={() => void applyPreview()}>{t("Apply")}</Button>
              <Button disabled={busy} onClick={discardPreview}>{t("Discard")}</Button>
            </div>
          </div>
        )}
        <WarningsBar warnings={plan.warnings} items={plan.items} onShow={show} />
        <DndContext sensors={sensors} collisionDetection={laneCollision}
                    onDragStart={onDragStart} onDragEnd={onDragEnd} onDragCancel={() => { setDragging(null); dragShift.current = null; }}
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
                    <PlannerGrid day={day} rooms={plan.rooms} tracks={plan.tracks} items={shownItems} ghostIds={preview?.ghostIds}
                                 warnings={warnings} onOpenPlace={setPlacing} disabled={disabled} busy={busy}
                                 activeId={dragging?.id ?? null} />
                  )}
                </>
              )}
            </div>
            <aside className="w-full shrink-0 lg:w-72">
              <UnscheduledList items={shownItems} tracks={plan.tracks} filter={trackFilter} onFilter={setTrackFilter}
                               onOpenPlace={setPlacing} disabled={disabled || plan.days.length === 0} busy={busy} />
            </aside>
          </div>
          {/* No margin from the surrounding `space-y-*`: it would shift the fixed overlay (and with it the
              drop time) 16 px below the card. */}
          <DragOverlay dropAnimation={null} style={{ margin: 0 }}>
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
