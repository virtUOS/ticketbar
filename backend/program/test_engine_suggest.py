# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date

from django.test import SimpleTestCase

from program.engine.model import Person, PlanDay, PlanItem
from program.engine.suggest import Placement, Suggestion, suggest

D1 = date(2027, 10, 5)
D2 = date(2027, 10, 6)
H = 60


def day(d=D1, start=9 * H, end=13 * H):
    return PlanDay(d, start, end)


def placed(id, start, duration, *, d=D1, room=1, plenary=False, track=None, people=()):
    return PlanItem(
        id=id, kind="talk", date=d, start=start, duration=duration,
        room=None if plenary else room, plenary=plenary, track=track,
        people=tuple(people), registration_ended=False,
    )


def pending(id, duration, *, track=None, people=()):
    return PlanItem(
        id=id, kind="talk", date=None, start=None, duration=duration, room=None,
        plenary=False, track=track, people=tuple(people), registration_ended=False,
    )


ANNA = Person("n:anna", "Anna")


class SuggestTests(SimpleTestCase):
    def test_fills_gap_between_breaks(self):
        pause = placed(1, 10 * H + 30, 30, plenary=True)
        s = suggest([day()], [1], [pause], [pending(10, 90)], 15)
        self.assertEqual(s.placements, (Placement(10, D1, 9 * H, 1),))
        self.assertEqual(s.unplaced, ())

    def test_longest_first(self):
        blocks = [placed(1, 9 * H, 90, plenary=True), placed(2, 12 * H, 60, plenary=True)]
        s = suggest([day()], [1], blocks, [pending(10, 45), pending(11, 90)], 15)
        self.assertEqual([p.id for p in s.placements], [11])
        self.assertEqual(s.unplaced, (10,))

    def test_never_moves_placed(self):
        existing = [placed(1, 9 * H, 45)]
        before = list(existing)
        s = suggest([day()], [1], existing, [pending(10, 45)], 15)
        self.assertEqual(existing, before)
        self.assertEqual(s.placements, (Placement(10, D1, 9 * H + 45, 1),))

    def test_avoids_person_conflict(self):
        existing = [placed(1, 9 * H, 60, room=1, people=[ANNA])]
        s = suggest([day()], [1, 2], existing, [pending(10, 60, people=[ANNA])], 15)
        self.assertEqual(s.placements, (Placement(10, D1, 10 * H, 1),))

    def test_prefers_different_times_for_same_track(self):
        existing = [placed(1, 9 * H, 60, room=1, track=5)]
        s = suggest([day()], [1, 2], existing, [pending(10, 60, track=5)], 15)
        # room 2 at 09:00 would overlap the same track; 10:00 does not
        self.assertEqual(s.placements[0].start, 10 * H)

    def test_track_prefers_its_room(self):
        existing = [placed(1, 11 * H, 60, room=2, track=2)]
        s = suggest([day()], [1, 2], existing, [pending(10, 60, track=2)], 15)
        self.assertEqual(s.placements, (Placement(10, D1, 9 * H, 2),))

    def test_snaps_to_grid(self):
        s = suggest([day(start=9 * H + 5)], [1], [], [pending(10, 45)], 15)
        self.assertEqual(s.placements[0].start, 9 * H + 15)

    def test_no_rooms_all_unplaced(self):
        s = suggest([day()], [], [], [pending(10, 45), pending(11, 90)], 15)
        self.assertEqual(s, Suggestion((), (11, 10)))

    def test_too_long_for_any_gap_unplaced(self):
        s = suggest([day()], [1], [], [pending(10, 5 * H)], 15)
        self.assertEqual(s, Suggestion((), (10,)))

    def test_suggestions_do_not_collide_with_each_other(self):
        s = suggest([day(end=10 * H)], [1], [], [pending(10, 60), pending(11, 60)], 15)
        self.assertEqual([p.id for p in s.placements], [10])
        self.assertEqual(s.unplaced, (11,))

    def test_uses_later_day(self):
        days = [day(D1, 9 * H, 10 * H), day(D2, 9 * H, 12 * H)]
        s = suggest(days, [1], [], [pending(10, 120)], 15)
        self.assertEqual(s.placements, (Placement(10, D2, 9 * H, 1),))

    def test_deterministic(self):
        days = [day(D1), day(D2)]
        pend = [pending(i, 30 + 15 * (i % 3), track=i % 2 or None) for i in range(1, 9)]
        a = suggest(days, [1, 2, 3], [], pend, 15)
        b = suggest(days, [1, 2, 3], [], list(reversed(pend)), 15)
        self.assertEqual(a, b)
