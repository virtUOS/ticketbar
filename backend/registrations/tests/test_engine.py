# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import datetime, timedelta, timezone
from unittest import TestCase

from registrations.engine.allocation import (
    QuotaState,
    WaitEntry,
    choose_quota,
    decide,
    is_open,
    promotions,
    waiting_order,
)
from registrations.engine.status import (
    ACTIVE,
    CONFIRMED,
    HOLDS_SEAT,
    PENDING,
    WAITLISTED,
)

NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


def q(**kw):
    return QuotaState(
        **{
            "id": 1,
            "access": "public",
            "uni_only": False,
            "opens_at": None,
            "closes_at": None,
            "seats": 10,
            "acceptance": "auto",
            "auto_limit": None,
            "when_full": "waitlist",
            "held": 0,
            "confirmed": 0,
            **kw,
        }
    )


class StatusTests(TestCase):
    def test_sets(self):
        self.assertEqual(HOLDS_SEAT, {PENDING, CONFIRMED})
        self.assertEqual(ACTIVE, {PENDING, CONFIRMED, WAITLISTED})


class ChooseQuotaTests(TestCase):
    def test_early_bird_is_chosen_first(self):
        early = q(id=1, closes_at=NOW + timedelta(days=3))
        general = q(id=2)
        self.assertEqual(choose_quota([general, early], NOW, None).id, 1)

    def test_closed_window_is_skipped(self):
        early = q(id=1, closes_at=NOW - timedelta(seconds=1))
        general = q(id=2)
        self.assertEqual(choose_quota([early, general], NOW, None).id, 2)

    def test_code_quota_not_chosen_without_code(self):
        vip = q(id=1, access="code")
        self.assertIsNone(choose_quota([vip], NOW, None))
        self.assertEqual(choose_quota([vip], NOW, 1).id, 1)

    def test_code_quota_must_be_open(self):
        vip = q(id=1, access="code", opens_at=NOW + timedelta(days=1))
        self.assertIsNone(choose_quota([vip, q(id=2)], NOW, 1))

    def test_tie_takes_first_in_input_order(self):
        self.assertEqual(choose_quota([q(id=5), q(id=3)], NOW, None).id, 5)

    def test_not_yet_open_skipped(self):
        later = q(id=1, opens_at=NOW + timedelta(seconds=1))
        self.assertIsNone(choose_quota([later], NOW, None))

    def test_full_closed_early_bird_falls_through_to_general(self):
        early = q(id=1, held=10, when_full="closed", closes_at=NOW + timedelta(days=3))
        general = q(id=2)
        self.assertEqual(choose_quota([early, general], NOW, None).id, 2)

    def test_all_full_prefers_waitlist_quota_in_order(self):
        early = q(id=1, held=10, closes_at=NOW + timedelta(days=3))
        general = q(id=2, held=10)
        self.assertEqual(choose_quota([general, early], NOW, None).id, 1)

    def test_all_full_closed_returns_first(self):
        early = q(id=1, held=10, when_full="closed", closes_at=NOW + timedelta(days=3))
        general = q(id=2, held=10, when_full="closed")
        self.assertEqual(choose_quota([general, early], NOW, None).id, 1)

    def test_fit_check_counts_size(self):
        early = q(id=1, held=8, closes_at=NOW + timedelta(days=3))
        general = q(id=2)
        self.assertEqual(choose_quota([early, general], NOW, None, 2).id, 1)
        self.assertEqual(choose_quota([early, general], NOW, None, 3).id, 2)

    def test_is_open_boundaries(self):
        self.assertTrue(is_open(q(opens_at=NOW), NOW))
        self.assertFalse(is_open(q(closes_at=NOW), NOW))


class DecideTests(TestCase):
    def test_auto_until_switches_to_pending_after_limit(self):
        self.assertEqual(
            decide(q(acceptance="auto_until", auto_limit=3, held=2, confirmed=2), 1).status,
            CONFIRMED,
        )
        self.assertEqual(
            decide(q(acceptance="auto_until", auto_limit=3, held=3, confirmed=3), 1).status,
            PENDING,
        )

    def test_review_is_pending(self):
        d = decide(q(acceptance="review"), 1)
        self.assertEqual((d.status, d.quota_id, d.reason), (PENDING, 1, None))

    def test_companions_that_do_not_fit_go_to_waitlist(self):
        self.assertEqual(decide(q(held=8), 3).status, WAITLISTED)

    def test_full_and_closed_rejects(self):
        d = decide(q(held=10, when_full="closed"), 1)
        self.assertIsNone(d.status)
        self.assertEqual(d.reason, "full_closed")


class PromotionTests(TestCase):
    def test_promotion_does_not_let_smaller_entry_overtake(self):
        wl = [WaitEntry(10, 1, 3, True), WaitEntry(11, 1, 1, True)]
        self.assertEqual(promotions([q(id=1, held=8)], wl), [])

    def test_promotion_skips_unverified(self):
        wl = [WaitEntry(10, 1, 1, False), WaitEntry(11, 1, 1, True)]
        self.assertEqual(promotions([q(id=1, held=9)], wl), [(11, 1, CONFIRMED)])

    def test_promotion_prefers_own_quota_then_public(self):
        vip = q(id=1, access="code", held=4, seats=5)
        pub = q(id=2, held=10)
        wl = [WaitEntry(10, 2, 1, True), WaitEntry(11, 1, 1, True)]
        self.assertEqual(promotions([vip, pub], wl), [(11, 1, CONFIRMED)])

    def test_public_seat_goes_to_waiter_of_other_public_quota(self):
        early = q(id=1, held=9)
        general = q(id=2, held=10)
        self.assertEqual(
            promotions([early, general], [WaitEntry(10, 2, 1, True)]),
            [(10, 1, CONFIRMED)],
        )

    def test_code_quota_seat_not_given_to_other_quota_waiter(self):
        vip = q(id=1, access="code", held=4, seats=5)
        pub = q(id=2, held=10)
        self.assertEqual(promotions([vip, pub], [WaitEntry(10, 2, 1, True)]), [])

    def test_code_quota_waiter_not_promoted_into_public_quota(self):
        vip = q(id=1, access="code", held=5, seats=5)
        pub = q(id=2, held=9)
        self.assertEqual(promotions([vip, pub], [WaitEntry(10, 1, 1, True)]), [])

    def test_state_updates_and_review_status(self):
        quota = q(id=1, held=8, acceptance="review")
        wl = [WaitEntry(10, 1, 1, True), WaitEntry(11, 1, 1, True), WaitEntry(12, 1, 1, True)]
        self.assertEqual(promotions([quota], wl), [(10, 1, PENDING), (11, 1, PENDING)])

    def test_auto_until_running_confirmed(self):
        quota = q(id=1, held=0, seats=5, acceptance="auto_until", auto_limit=2)
        wl = [WaitEntry(i, 1, 1, True) for i in (10, 11, 12)]
        self.assertEqual(
            promotions([quota], wl),
            [(10, 1, CONFIRMED), (11, 1, CONFIRMED), (12, 1, PENDING)],
        )

    def test_entry_promoted_only_once(self):
        a = q(id=1, held=9)
        b = q(id=2, held=9)
        self.assertEqual(promotions([a, b], [WaitEntry(10, 1, 1, True)]), [(10, 1, CONFIRMED)])

    def test_unknown_quota_never_promoted(self):
        self.assertEqual(promotions([q(id=1)], [WaitEntry(10, 99, 1, True)]), [])

    def test_window_does_not_block_promotion(self):
        quota = q(id=1, held=9, closes_at=NOW - timedelta(days=1))
        self.assertEqual(promotions([quota], [WaitEntry(10, 1, 1, True)]), [(10, 1, CONFIRMED)])

    def test_public_quota_prefers_own_later_waiter(self):
        early = q(id=1, held=9)
        general = q(id=2, held=10)
        wl = [WaitEntry(10, 2, 1, True), WaitEntry(11, 1, 1, True)]
        self.assertEqual(promotions([early, general], wl), [(11, 1, CONFIRMED)])

    def test_oversized_foreign_waiter_blocks_smaller_behind_it(self):
        early = q(id=1, held=9)
        general = q(id=2, held=10)
        wl = [WaitEntry(10, 2, 3, True), WaitEntry(11, 2, 1, True)]
        self.assertEqual(promotions([early, general], wl), [])


class UniQuotaTests(TestCase):
    def test_uni_free_seat_first(self):
        pub = q(id=1)
        uni = q(id=2, uni_only=True)
        self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 2)

    def test_public_free_seat_before_uni_waitlist(self):
        pub = q(id=1)
        uni = q(id=2, uni_only=True, seats=1, held=1)
        self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 1)

    def test_uni_waitlist_before_public_waitlist(self):
        pub = q(id=1, seats=1, held=1)
        uni = q(id=2, uni_only=True, seats=1, held=1)
        self.assertEqual(choose_quota([pub, uni], NOW, None, uni_quota_ids=frozenset({2})).id, 2)

    def test_uni_quota_invisible_without_match(self):
        uni = q(id=2, uni_only=True)
        self.assertIsNone(choose_quota([uni], NOW, None))
        self.assertIsNone(choose_quota([uni], NOW, None, uni_quota_ids=frozenset({99})))

    def test_uni_quota_ordered_by_closing(self):
        a = q(id=1, uni_only=True)
        b = q(id=2, uni_only=True, closes_at=NOW + timedelta(days=1))
        self.assertEqual(choose_quota([a, b], NOW, None, uni_quota_ids=frozenset({1, 2})).id, 2)

    def test_uni_seat_promotes_only_own_waiters(self):
        pub = q(id=1, seats=1, held=1)
        uni = q(id=2, uni_only=True, seats=1, held=0)
        waitlist = [WaitEntry(10, 1, 1, True), WaitEntry(11, 2, 1, True)]
        self.assertEqual(promotions([pub, uni], waitlist), [(11, 2, CONFIRMED)])

    def test_public_seat_not_given_to_uni_waiters(self):
        pub = q(id=1, seats=1, held=0)
        uni = q(id=2, uni_only=True, seats=1, held=1)
        self.assertEqual(promotions([pub, uni], [WaitEntry(11, 2, 1, True)]), [])

    def test_waiting_order_uni_separate(self):
        self.assertEqual(
            waiting_order(
                [(1, True), (2, False)],
                [WaitEntry(10, 2, 1, True), WaitEntry(11, 1, 1, True)],
            ),
            [11, 10],
        )
        # A uni waiter must not be pulled into the public pool of quota 1.
        self.assertEqual(
            waiting_order(
                [(1, True), (2, False), (3, True)],
                [WaitEntry(10, 2, 1, True), WaitEntry(11, 3, 1, True), WaitEntry(12, 1, 1, True)],
            ),
            [12, 11, 10],
        )
