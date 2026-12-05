# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date

from django.test import SimpleTestCase

from program.engine.conflicts import check
from program.engine.model import (
    Person,
    PlanDay,
    PlanItem,
    PlanWarning,
    normalize_name,
)

D1 = date(2027, 10, 5)
D2 = date(2027, 10, 6)
DAYS = [PlanDay(D1, 8 * 60, 18 * 60), PlanDay(D2, 8 * 60, 18 * 60)]


def item(id, start=9 * 60, duration=45, *, d=D1, room=1, plenary=False, people=(),
         registration_ended=False, kind="talk", track=None):
    return PlanItem(
        id=id, kind=kind, date=d, start=start, duration=duration, room=room,
        plenary=plenary, track=track, people=tuple(people),
        registration_ended=registration_ended,
    )


class ConflictTests(SimpleTestCase):
    def test_normalize_name(self):
        self.assertEqual(normalize_name("  Anna   Muster "), "anna muster")

    def test_end_property(self):
        self.assertEqual(item(1, 540, 45).end, 585)

    def test_no_warnings_for_clean_plan(self):
        self.assertEqual(check(DAYS, [item(1), item(2, 11 * 60), item(3, room=2)]), [])

    def test_room_overlap_same_room(self):
        self.assertEqual(
            check(DAYS, [item(2, 9 * 60 + 30), item(1)]),
            [PlanWarning("room_overlap", (1, 2))],
        )

    def test_touching_intervals_do_not_overlap(self):
        self.assertEqual(check(DAYS, [item(1, 9 * 60), item(2, 9 * 60 + 45)]), [])

    def test_different_dates_do_not_overlap(self):
        self.assertEqual(check(DAYS, [item(1), item(2, d=D2)]), [])

    def test_break_overlap_with_room_session(self):
        got = check(DAYS, [item(1, plenary=True, room=None), item(2, room=1)])
        self.assertEqual(got, [PlanWarning("break_overlap", (1, 2))])

    def test_person_overlap_across_rooms_by_registration(self):
        p = Person("r:7", "Anna")
        got = check(DAYS, [item(1, people=[p]), item(2, room=2, people=[p])])
        self.assertEqual(got, [PlanWarning("person_overlap", (1, 2), "Anna")])

    def test_person_overlap_by_normalized_name(self):
        a = Person("n:" + normalize_name("  Anna   Muster"), "  Anna   Muster")
        b = Person("n:" + normalize_name("anna muster"), "anna muster")
        got = check(DAYS, [item(2, room=2, people=[b]), item(1, people=[a])])
        self.assertEqual(
            got, [PlanWarning("person_overlap", (1, 2), "  Anna   Muster")]
        )

    def test_person_overlap_one_warning_per_person(self):
        a, b = Person("r:1", "A"), Person("r:2", "B")
        got = check(DAYS, [item(1, people=[a, b]), item(2, room=2, people=[b, a])])
        self.assertEqual(
            got,
            [
                PlanWarning("person_overlap", (1, 2), "A"),
                PlanWarning("person_overlap", (1, 2), "B"),
            ],
        )

    def test_outside_day_start_end_and_unknown_date(self):
        got = check(
            DAYS,
            [
                item(1, 7 * 60 + 30),
                item(2, 17 * 60 + 30, 45, room=2),
                item(3, d=date(2027, 10, 9), room=3),
                item(4, 8 * 60, 600, room=4),
            ],
        )
        self.assertEqual(got, [PlanWarning("outside_day", (i,)) for i in (1, 2, 3)])

    def test_registration_ended(self):
        got = check(DAYS, [item(1, registration_ended=True)])
        self.assertEqual(got, [PlanWarning("registration_ended", (1,))])

    def test_unplaced_items_ignored(self):
        un = PlanItem(1, "talk", None, None, 45, None, False, None, (), True)
        part = PlanItem(2, "talk", D1, None, 45, 1, False, None, (), True)
        self.assertEqual(check(DAYS, [un, part, item(3)]), [])

    def test_output_is_sorted_and_deterministic(self):
        p = Person("r:1", "A")
        items = [
            item(5, 12 * 60, registration_ended=True, room=5),
            item(4, 7 * 60, 45, room=6),
            item(3, 9 * 60 + 10, room=2, people=[p]),
            item(2, 9 * 60 + 20, room=1),
            item(1, people=[p]),
            item(6, 9 * 60, 45, plenary=True, room=None),
        ]
        expected = [
            PlanWarning("person_overlap", (1, 3), "A"),
            PlanWarning("break_overlap", (1, 6)),
            PlanWarning("break_overlap", (2, 6)),
            PlanWarning("break_overlap", (3, 6)),
            PlanWarning("room_overlap", (1, 2)),
            PlanWarning("outside_day", (4,)),
            PlanWarning("registration_ended", (5,)),
        ]
        self.assertEqual(check(DAYS, items), expected)
        self.assertEqual(check(DAYS, list(reversed(items))), expected)
