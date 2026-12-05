# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Conflict check of a program plan: pure, no Django."""
from __future__ import annotations

from itertools import combinations

from program.engine.model import PlanDay, PlanItem, PlanWarning

CODE_ORDER = (
    "person_overlap",
    "break_overlap",
    "room_overlap",
    "outside_day",
    "registration_ended",
)


def _overlap(a: PlanItem, b: PlanItem) -> bool:
    return a.date == b.date and a.start < b.end and b.start < a.end


def check(days: list[PlanDay], items: list[PlanItem]) -> list[PlanWarning]:
    placed = sorted(
        (i for i in items if i.date is not None and i.start is not None),
        key=lambda i: i.id,
    )
    by_date = {d.date: d for d in days}
    found: list[PlanWarning] = []

    for a, b in combinations(placed, 2):  # a.id <= b.id
        if not _overlap(a, b):
            continue
        pair = (a.id, b.id)
        b_keys = {p.key for p in b.people}
        seen = set()
        for p in a.people:
            if p.key in b_keys and p.key not in seen:
                seen.add(p.key)
                found.append(PlanWarning("person_overlap", pair, p.name))
        if a.plenary or b.plenary:
            found.append(PlanWarning("break_overlap", pair))
        elif a.room is not None and a.room == b.room:
            found.append(PlanWarning("room_overlap", pair))

    for i in placed:
        day = by_date.get(i.date)
        if day is None or i.start < day.start or i.end > day.end:
            found.append(PlanWarning("outside_day", (i.id,)))
        if i.registration_ended:
            found.append(PlanWarning("registration_ended", (i.id,)))

    found.sort(key=lambda w: (CODE_ORDER.index(w.code), w.items, w.person or ""))
    return found
