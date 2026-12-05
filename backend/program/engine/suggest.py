# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Deterministic placement suggestion for unscheduled sessions: pure, no Django."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from datetime import date as date_type

from program.engine.conflicts import _overlap
from program.engine.model import PlanDay, PlanItem


@dataclass(frozen=True)
class Placement:
    id: int
    date: date_type
    start: int
    room: int


@dataclass(frozen=True)
class Suggestion:
    placements: tuple[Placement, ...]
    unplaced: tuple[int, ...]


def _preferred_room(track: int, rooms: list[int], occupied: list[PlanItem]) -> int | None:
    counts = Counter(
        i.room for i in occupied if i.track == track and not i.plenary and i.room in rooms
    )
    if not counts:
        return None
    best = max(counts.values())
    return min((r for r in counts if counts[r] == best), key=rooms.index)


def suggest(
    days: list[PlanDay],
    rooms: list[int],
    placed: list[PlanItem],
    pending: list[PlanItem],
    snap: int,
) -> Suggestion:
    occupied = [i for i in placed if i.date is not None and i.start is not None]
    placements: list[Placement] = []
    unplaced: list[int] = []
    ordered_days = sorted(days, key=lambda d: d.date)

    for session in sorted(pending, key=lambda i: (-i.duration, i.id)):
        preferred = (
            _preferred_room(session.track, rooms, occupied)
            if session.track is not None
            else None
        )
        session_people = {p.key for p in session.people}
        best_key = None
        best = None
        for day in ordered_days:
            first = -(-day.start // snap) * snap
            start = first
            while start + session.duration <= day.end:
                for room_index, room in enumerate(rooms):
                    cand = replace(session, date=day.date, start=start, room=room)
                    feasible = True
                    same_track = False
                    for o in occupied:
                        if not _overlap(cand, o):
                            continue
                        if o.plenary or o.room == room:
                            feasible = False
                            break
                        if session_people & {p.key for p in o.people}:
                            feasible = False
                            break
                        if session.track is not None and o.track == session.track:
                            same_track = True
                    if not feasible:
                        continue
                    not_preferred = (
                        session.track is not None
                        and preferred is not None
                        and room != preferred
                    )
                    key = (same_track, not_preferred, day.date, start, room_index)
                    if best_key is None or key < best_key:
                        best_key, best = key, cand
                start += snap
        if best is None:
            unplaced.append(session.id)
            continue
        occupied.append(best)
        placements.append(Placement(best.id, best.date, best.start, best.room))

    return Suggestion(tuple(placements), tuple(unplaced))
