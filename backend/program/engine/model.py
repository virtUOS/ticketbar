# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Plain data types of the program planner (standard library only).

Times are minutes after midnight; dates are ``datetime.date``."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


def normalize_name(name: str) -> str:
    return " ".join(name.split()).lower()


@dataclass(frozen=True)
class PlanDay:
    date: date
    start: int
    end: int


@dataclass(frozen=True)
class Person:
    key: str  # "r:<registration_id>" or "n:<normalized name>"
    name: str


@dataclass(frozen=True)
class PlanItem:
    id: int
    kind: str
    date: date | None
    start: int | None
    duration: int
    room: int | None
    plenary: bool
    track: int | None
    people: tuple[Person, ...]
    registration_ended: bool

    @property
    def end(self) -> int:
        return self.start + self.duration


@dataclass(frozen=True)
class PlanWarning:
    code: str
    items: tuple[int, ...]
    person: str | None = None
