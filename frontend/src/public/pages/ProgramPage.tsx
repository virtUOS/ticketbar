// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { useParams } from "react-router-dom";
import { PublicError, getProgram } from "../api";
import { EventTabs } from "../components/EventTabs";
import { EmbedLayout, PageLayout, useLang, useT } from "../layout";
import { publicErrorText } from "../lib/errors";
import { TIME_ZONE } from "../lib/format";
import {
  TRACK_DOT,
  dayGrid,
  dayRange,
  defaultDay,
  formatProgramDay,
  itemsOfDay,
  roomsOfDay,
  toMinutes,
  type ProgramData,
  type ProgramItem,
} from "../lib/program";

const ROW_MINUTES = 5;
const HALF_HOUR = 30;

/** Today in Berlin as "YYYY-MM-DD" (en-CA formats exactly like that). */
const berlinToday = () => new Intl.DateTimeFormat("en-CA", { timeZone: TIME_ZONE }).format(new Date());

/** "HH:MM" from minutes after midnight; no wrap at 24 so it matches "25:00" from the API. */
const clock = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;

const notice = "mt-4 rounded-md border border-slate-400 bg-slate-50 p-3 dark:border-slate-500 dark:bg-slate-900";
const label = "rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-700 dark:bg-slate-800 dark:text-slate-200";

/** `/e/:slug/program`: the public program of an event. */
export function ProgramRoute() {
  const { slug = "" } = useParams();
  return <ProgramPage key={slug} slug={slug} variant="page" />;
}

type Lookup = {
  room: (id: number | null) => string | null;
  track: (id: number | null) => { name: string; dot: string } | null;
};

/** `back` (embed only): a link shown above the tabs, e.g. back to the organizer list. */
export function ProgramPage({ slug, variant, back }: { slug: string; variant: "page" | "embed"; back?: ReactNode }) {
  const t = useT();
  const lang = useLang();
  const embed = variant === "embed";
  const [data, setData] = useState<ProgramData | null>(null);
  const [missing, setMissing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [day, setDay] = useState<string | null>(null);
  const [track, setTrack] = useState<number | null>(null);

  // GET only. Re-fetched on language or slug change; day and track survive a
  // language switch as long as they still exist.
  useEffect(() => {
    let alive = true;
    setMissing(false);
    getProgram(slug, lang).then(
      (next) => {
        if (!alive) return;
        setData(next);
        setLoadError(null);
        setDay((prev) =>
          prev && next.days.some((d) => d.date === prev) ? prev : defaultDay(next.days, next.items, berlinToday()),
        );
        setTrack((prev) => (prev !== null && next.tracks.some((tr) => tr.id === prev) ? prev : null));
      },
      (err: unknown) => {
        if (!alive) return;
        if (err instanceof PublicError && err.code === "not_found") {
          setData(null);
          setMissing(true);
        } else {
          setLoadError(publicErrorText(err instanceof PublicError ? err.code : "network", t, err instanceof PublicError ? err.retryAfter : undefined));
        }
      },
    );
    return () => {
      alive = false;
    };
    // `t` changes with `lang` only.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug, lang]);

  useEffect(() => {
    document.title = `${t("Program")} – ${data?.event.title ?? "ticketBAR"}`;
  }, [data, t]);

  const lookup = useMemo<Lookup>(() => {
    const rooms = new Map((data?.rooms ?? []).map((r) => [r.id, r.name]));
    const tracks = new Map((data?.tracks ?? []).map((tr) => [tr.id, tr]));
    return {
      room: (id) => (id === null ? null : rooms.get(id) ?? null),
      track: (id) => {
        const tr = id === null ? undefined : tracks.get(id);
        return tr ? { name: tr.name, dot: TRACK_DOT[tr.color] ?? "bg-slate-400" } : null;
      },
    };
  }, [data]);

  const wrap = (children: ReactNode) =>
    embed ? <EmbedLayout>{children}</EmbedLayout> : <PageLayout>{children}</PageLayout>;

  if (missing) {
    return wrap(
      <>
        {back}
        <h1 className="text-2xl font-semibold">{t("Program not found")}</h1>
      </>,
    );
  }
  if (!data) {
    return wrap(
      <>
        {back}
        {loadError ? <p role="alert">{loadError}</p> : <p role="status">{t("Loading …")}</p>}
      </>,
    );
  }

  const hasItems = data.published && data.items.length > 0;
  const current = data.days.find((d) => d.date === day) ?? null;

  return wrap(
    <>
      {back}
      <EventTabs slug={data.event.slug} pages={data.pages} active="program" embed={embed} program={hasItems} />
      <h1 className="text-2xl font-semibold">{t("Program")}</h1>
      <p className="mt-1 text-slate-600 dark:text-slate-300">{data.event.title}</p>
      {/* A failed reload (e.g. after a language switch) keeps the last program visible. */}
      {loadError && (
        <p role="alert" className={notice}>
          {loadError}
        </p>
      )}
      {!data.published ? (
        <p className={notice}>{t("The program has not been published yet.")}</p>
      ) : !hasItems ? (
        <p className={notice}>{t("The program is still empty.")}</p>
      ) : (
        <>
          <div className="mt-4 flex flex-wrap items-end justify-between gap-3">
            {data.days.length >= 2 ? (
              <DayTabs days={data.days.map((d) => d.date)} selected={day} onSelect={setDay} lang={lang} />
            ) : (
              <span />
            )}
            {data.tracks.length > 0 && (
              <label className="flex items-center gap-2 text-sm">
                <span>{t("Track")}</span>
                <select
                  value={track === null ? "" : String(track)}
                  onChange={(e) => setTrack(e.target.value === "" ? null : Number(e.target.value))}
                  className="rounded-md border border-slate-400 bg-white px-2 py-1 dark:border-slate-500 dark:bg-slate-900"
                >
                  <option value="">{t("All tracks")}</option>
                  {data.tracks.map((tr) => (
                    <option key={tr.id} value={tr.id}>
                      {tr.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
          {current && (
            <div
              id="program-day"
              role={data.days.length >= 2 ? "tabpanel" : undefined}
              aria-labelledby={data.days.length >= 2 ? `program-day-${current.date}` : undefined}
              className="mt-4"
            >
              <DayView data={data} date={current.date} track={track} lookup={lookup} />
            </div>
          )}
        </>
      )}
    </>,
  );
}

function DayTabs({
  days,
  selected,
  onSelect,
  lang,
}: {
  days: string[];
  selected: string | null;
  onSelect: (date: string) => void;
  lang: string;
}) {
  const t = useT();
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKeyDown = (e: KeyboardEvent, index: number) => {
    const next =
      e.key === "ArrowRight"
        ? (index + 1) % days.length
        : e.key === "ArrowLeft"
          ? (index - 1 + days.length) % days.length
          : e.key === "Home"
            ? 0
            : e.key === "End"
              ? days.length - 1
              : -1;
    if (next < 0) return;
    e.preventDefault();
    onSelect(days[next]);
    refs.current[next]?.focus();
  };
  return (
    <div role="tablist" aria-label={t("Days")} className="flex flex-wrap gap-1 border-b border-slate-200 dark:border-slate-800">
      {days.map((date, index) => {
        const active = date === selected;
        return (
          <button
            key={date}
            ref={(el) => {
              refs.current[index] = el;
            }}
            type="button"
            role="tab"
            id={`program-day-${date}`}
            aria-selected={active}
            aria-controls="program-day"
            tabIndex={active ? 0 : -1}
            onClick={() => onSelect(date)}
            onKeyDown={(e) => onKeyDown(e, index)}
            className={
              active
                ? "-mb-px border-b-2 border-brand-600 px-3 py-1.5 font-semibold text-brand-700 dark:border-brand-300 dark:text-brand-300"
                : "-mb-px border-b-2 border-transparent px-3 py-1.5 text-slate-700 hover:text-brand-700 dark:text-slate-300"
            }
          >
            {formatProgramDay(date, lang)}
          </button>
        );
      })}
    </div>
  );
}

/** Both views are in the DOM; CSS shows the grid from `md:` and the list below. */
function DayView({ data, date, track, lookup }: { data: ProgramData; date: string; track: number | null; lookup: Lookup }) {
  const t = useT();
  const items = itemsOfDay(data, date, track);
  const day = data.days.find((d) => d.date === date)!;
  if (items.length === 0) {
    return (
      <p className="text-slate-600 dark:text-slate-300">
        {t(track === null ? "No program items on this day." : "No items of this track on this day.")}
      </p>
    );
  }
  const sorted = [...items].sort(
    (a, b) => toMinutes(a.start) - toMinutes(b.start) || toMinutes(a.end) - toMinutes(b.end) || a.id - b.id,
  );
  // In the grid a track is only a coloured dot: name the colours of this day's tracks.
  const legend = data.tracks.filter((tr) => items.some((i) => i.track === tr.id));
  return (
    <>
      {legend.length > 0 && (
        <ul aria-hidden="true" className="mb-2 hidden flex-wrap gap-x-4 gap-y-1 text-sm text-slate-700 md:flex dark:text-slate-300">
          {legend.map((tr) => {
            const info = lookup.track(tr.id)!;
            return (
              <li key={tr.id} className="flex items-center gap-1.5">
                <span className={`inline-block h-2.5 w-2.5 rounded-full ${info.dot}`} />
                {info.name}
              </li>
            );
          })}
        </ul>
      )}
      <div className="hidden md:block">
        <Grid items={items} day={day} data={data} lookup={lookup} />
      </div>
      <ol className="space-y-2 md:hidden">
        {sorted.map((item) => (
          <li key={item.id}>
            <ItemCard item={item} prefix="list" lookup={lookup} labels />
          </li>
        ))}
      </ol>
    </>
  );
}

function Grid({
  items,
  day,
  data,
  lookup,
}: {
  items: ProgramItem[];
  day: ProgramData["days"][number];
  data: ProgramData;
  lookup: Lookup;
}) {
  const range = dayRange(day, items);
  const grid = dayGrid(items, roomsOfDay(data.rooms, items), range);
  const rows = (range.end - range.start) / ROW_MINUTES;
  const halfHours: number[] = [];
  for (let m = range.start; m < range.end; m += HALF_HOUR) halfHours.push(m);
  // Grid lines: column 1 is the time column, row 1 the room heads.
  const columns = ["4rem", ...grid.columns.map((c) => `repeat(${c.span}, minmax(${10 / c.span}rem, 1fr))`)].join(" ");
  const heads: { name: string | null; start: number; span: number }[] = [];
  let start = 2;
  for (const c of grid.columns) {
    heads.push({ name: c.room?.name ?? null, start, span: c.span });
    start += c.span;
  }
  return (
    <div className="overflow-x-auto">
      <div
        className="grid gap-x-1"
        style={{ gridTemplateColumns: columns, gridTemplateRows: `auto repeat(${rows}, minmax(0.375rem, auto))` }}
      >
        {heads.map((h) => (
          <div
            key={h.start}
            className="min-w-[10rem] break-words px-1 pb-1 text-sm font-semibold"
            style={{ gridRow: "1", gridColumn: `${h.start} / span ${h.span}` }}
          >
            {h.name}
          </div>
        ))}
        {halfHours.map((m) => {
          const row = (m - range.start) / ROW_MINUTES + 2;
          return (
            <div
              key={m}
              aria-hidden="true"
              className="border-t border-slate-200 pr-1 text-xs tabular-nums text-slate-500 dark:border-slate-800 dark:text-slate-400"
              style={{ gridRow: `${row} / span ${HALF_HOUR / ROW_MINUTES}`, gridColumn: "1 / -1" }}
            >
              {clock(m)}
            </div>
          );
        })}
        {grid.cells.map((cell) => (
          <div
            key={cell.items.map((i) => i.id).join("-")}
            className="relative py-0.5"
            style={{ gridRow: `${cell.rowStart + 1} / ${cell.rowEnd + 1}`, gridColumn: `${cell.colStart + 1} / span ${cell.colSpan}` }}
          >
            {cell.items.length === 1 ? (
              <ItemCard item={cell.items[0]} prefix="grid" lookup={lookup} fill />
            ) : (
              <div className="flex h-full flex-wrap gap-1">
                {cell.items.map((item) => (
                  <div key={item.id} className="min-w-[10rem] flex-1">
                    <ItemCard item={item} prefix="grid" lookup={lookup} labels />
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

/** One item: a disclosure button when it has an abstract or contributors,
 *  otherwise (a bare break) a plain box. `labels` adds room and track labels. */
function ItemCard({
  item,
  prefix,
  lookup,
  labels = false,
  fill = false,
}: {
  item: ProgramItem;
  prefix: "grid" | "list";
  lookup: Lookup;
  labels?: boolean;
  fill?: boolean;
}) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const expandable = item.abstract.trim() !== "" || item.contributors.length > 0;
  const tr = lookup.track(item.track);
  const room = item.plenary ? t("Plenary") : lookup.room(item.room);
  const id = `${prefix}-item-${item.id}`;
  const box = `${fill ? "h-full " : ""}w-full rounded-md border px-2 py-1 text-left text-sm ${
    item.kind === "break"
      ? "border-slate-200 bg-slate-50 text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-300"
      : "border-brand-200 bg-brand-50 dark:border-brand-800 dark:bg-brand-950"
  }`;

  const head = (
    <>
      <span className="flex flex-wrap items-center gap-x-2 gap-y-0.5">
        <span className="tabular-nums text-xs text-slate-600 dark:text-slate-300">
          {item.start}–{item.end}
        </span>
        {tr && (
          <span aria-hidden="true" className={`inline-block h-2.5 w-2.5 rounded-full ${tr.dot}`} />
        )}
        {item.changed && (
          <span className="rounded bg-amber-100 px-1.5 text-xs font-semibold text-amber-900 dark:bg-amber-900 dark:text-amber-100">
            {t("changed")}
          </span>
        )}
      </span>
      <span className="block font-semibold">{item.title}</span>
      {labels ? (
        <span className="mt-0.5 flex flex-wrap gap-1">
          {room && <span className={label}>{room}</span>}
          {tr && <span className={label}>{tr.name}</span>}
        </span>
      ) : (
        // Grid: room and track are only visual (column, dot); say them for screen readers.
        (room || tr) && <span className="sr-only">{[room, tr?.name].filter(Boolean).join(", ")}</span>
      )}
    </>
  );

  if (!expandable) return <div className={box}>{head}</div>;
  return (
    <div className={`${box} flex flex-col`}>
      <button type="button" aria-expanded={open} aria-controls={id} onClick={() => setOpen(!open)} className="w-full flex-1 text-left">
        {head}
        <span className="sr-only">{open ? t("Hide details") : t("Show details")}</span>
      </button>
      <div id={id} hidden={!open} className="pt-1 text-sm">
        {item.abstract.trim() !== "" && <p className="whitespace-pre-line">{item.abstract}</p>}
        {item.contributors.length > 0 && (
          <ul className="mt-1 text-slate-700 dark:text-slate-300">
            {item.contributors.map((c, i) => (
              <li key={i}>{c.affiliation ? `${c.name} (${c.affiliation})` : c.name}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
