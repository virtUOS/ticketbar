# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils.timezone import now

from events.codes import generate
from events.models import Event, Quota
from events.testing import make_event, make_quota
from registrations import services
from registrations.engine.status import (
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.services import RegistrationError, register


def reg(ev, email, **kw):
    kw.setdefault("answers", {})
    kw.setdefault("language", "de")
    kw.setdefault("first_name", email.split("@")[0])
    kw.setdefault("last_name", "Test")
    return register(ev, email=email, **kw)


def kinds(registration):
    return list(registration.timeline.values_list("kind", flat=True))


class Base(TestCase):
    def assertCode(self, code):
        return self.assertRaisesMessage(RegistrationError, code)

    def one_seat_event(self, **kw):
        kw.setdefault("require_email_verification", False)
        ev = make_event(**kw)
        q = ev.quotas.get()
        q.seats = 1
        q.save()
        return ev, q


class VerifyTests(Base):
    def test_verify_twice_is_noop(self):
        ev = make_event()
        r = reg(ev, "a@x.de")
        t = now()
        r = services.verify(r, now=t)
        self.assertEqual(r.email_verified_at, t)
        r = services.verify(r, now=t + timedelta(hours=1))
        r.refresh_from_db()
        self.assertEqual(r.email_verified_at, t)
        self.assertEqual(kinds(r).count("verified"), 1)

    def test_verify_after_expiry_raises_expired(self):
        ev = make_event()
        t0 = now()
        r = reg(ev, "a@x.de", now=t0)
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(hours=25)), 1)
        with self.assertCode("expired"):
            services.verify(r, now=t0 + timedelta(hours=26))
        r.refresh_from_db()
        self.assertIsNone(r.email_verified_at)

    def test_late_verify_expires_and_promotes(self):
        ev, q = self.one_seat_event(require_email_verification=True)
        t0 = now()
        a = reg(ev, "a@x.de", now=t0)
        b = reg(ev, "b@x.de", now=t0 + timedelta(minutes=1))
        services.verify(b, now=t0 + timedelta(minutes=2))
        self.assertEqual((a.status, b.status), (CONFIRMED, WAITLISTED))
        with self.assertCode("expired"):
            services.verify(a, now=t0 + timedelta(hours=25))
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.status, CANCELLED)  # persisted despite the error
        self.assertIsNone(a.email_verified_at)
        entry = a.timeline.last()
        self.assertEqual((entry.kind, entry.data), ("expired", {"from": CONFIRMED}))
        self.assertEqual(b.status, CONFIRMED)
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(hours=26)), 0)

    def test_verify_cancelled_not_verifiable(self):
        ev = make_event()
        r = reg(ev, "a@x.de")
        services.cancel(r)
        with self.assertCode("not_verifiable"):
            services.verify(r)

    def test_verify_lets_waiter_move_up(self):
        ev, q = self.one_seat_event(require_email_verification=True)
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        self.assertEqual(b.status, WAITLISTED)
        services.cancel(a)
        b.refresh_from_db()
        self.assertEqual(b.status, WAITLISTED)  # not eligible yet
        b = services.verify(b)
        self.assertEqual(b.status, CONFIRMED)
        self.assertEqual(kinds(b), ["registered", "verified", "status_changed"])


class CancelTests(Base):
    def test_cancel_promotes_next_waiting(self):
        ev, q = self.one_seat_event()
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        self.assertEqual((a.status, b.status), (CONFIRMED, WAITLISTED))
        a = services.cancel(a)
        self.assertEqual(a.status, CANCELLED)
        entry = a.timeline.last()
        self.assertEqual(entry.kind, "cancelled_by_participant")
        self.assertEqual(entry.data, {"from": CONFIRMED})
        b.refresh_from_db()
        self.assertEqual(b.status, CONFIRMED)
        entry = b.timeline.last()
        self.assertEqual(entry.kind, "status_changed")
        self.assertEqual(entry.data, {"from": "waitlisted", "to": "confirmed"})

    def test_promotion_into_other_public_quota_persists_quota(self):
        t = now()
        ev, general = self.one_seat_event()
        early = make_quota(
            ev,
            name="Frühbucher",
            seats=1,
            closes_at=t + timedelta(days=7),
            when_full=Quota.WhenFull.CLOSED,
        )
        a = reg(ev, "a@x.de", now=t)
        b = reg(ev, "b@x.de", now=t)
        w = reg(ev, "w@x.de", now=t)
        self.assertEqual(
            [(r.quota_id, r.status) for r in (a, b, w)],
            [(early.id, CONFIRMED), (general.id, CONFIRMED), (general.id, WAITLISTED)],
        )
        services.cancel(a, now=t)  # frees the early seat; general stays full
        w.refresh_from_db()
        self.assertEqual((w.quota_id, w.status), (early.id, CONFIRMED))
        entry = w.timeline.last()
        self.assertEqual(entry.kind, "status_changed")
        self.assertEqual(
            entry.data, {"from": WAITLISTED, "to": CONFIRMED, "quota_id": early.id}
        )

    def test_cancel_after_start_not_allowed(self):
        ev = make_event()
        r = reg(ev, "a@x.de")
        with self.assertCode("not_cancellable"):
            services.cancel(r, now=ev.starts_at)
        r.refresh_from_db()
        self.assertNotEqual(r.status, CANCELLED)

    def test_cancel_twice_not_allowed(self):
        ev = make_event()
        r = reg(ev, "a@x.de")
        services.cancel(r)
        with self.assertCode("not_cancellable"):
            services.cancel(r)

    def test_cancel_by_organizer_records_actor(self):
        user = get_user_model().objects.create_user(username="orga")
        ev = make_event()
        r = reg(ev, "a@x.de")
        t = now()
        r = services.cancel(r, by_participant=False, actor=user, now=t)
        entry = r.timeline.last()
        self.assertEqual(entry.kind, "status_changed")
        self.assertEqual(entry.data, {"from": CONFIRMED, "to": CANCELLED})
        self.assertEqual(entry.actor, user)
        self.assertEqual(r.status_changed_at, t)

    def test_no_promotion_after_cutoff(self):
        ev, q = self.one_seat_event(promote_until_hours_before=24)
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        services.cancel(a, now=ev.starts_at - timedelta(hours=2))
        b.refresh_from_db()
        self.assertEqual(b.status, WAITLISTED)
        self.assertEqual(services.promote(ev, now=ev.starts_at - timedelta(hours=2)), [])

    def test_promotion_before_cutoff(self):
        ev, q = self.one_seat_event(promote_until_hours_before=24)
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        services.cancel(a, now=ev.starts_at - timedelta(hours=25))
        b.refresh_from_db()
        self.assertEqual(b.status, CONFIRMED)

    def test_no_promotion_for_ended_event(self):
        ev, q = self.one_seat_event()
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        Event.objects.filter(pk=ev.pk).update(status=Event.Status.ENDED)
        services.cancel(a)
        b.refresh_from_db()
        self.assertEqual(b.status, WAITLISTED)


class DecidePendingTests(Base):
    def review_event(self):
        ev, q = self.one_seat_event()
        q.acceptance = Quota.Acceptance.REVIEW
        q.save()
        return ev, q

    def test_accept_confirms_with_actor(self):
        user = get_user_model().objects.create_user(username="orga")
        ev, q = self.review_event()
        r = reg(ev, "a@x.de")
        self.assertEqual(r.status, PENDING)
        r = services.decide_pending(r, accept=True, actor=user)
        self.assertEqual(r.status, CONFIRMED)
        entry = r.timeline.last()
        self.assertEqual(entry.data, {"from": PENDING, "to": CONFIRMED})
        self.assertEqual(entry.actor, user)

    def test_reject_pending_promotes_into_pending_when_review(self):
        ev, q = self.review_event()
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        self.assertEqual((a.status, b.status), (PENDING, WAITLISTED))
        a = services.decide_pending(a, accept=False, actor=None)
        self.assertEqual(a.status, REJECTED)
        b.refresh_from_db()
        self.assertEqual(b.status, PENDING)
        self.assertEqual(b.timeline.last().data, {"from": WAITLISTED, "to": PENDING})

    def test_not_pending(self):
        ev = make_event()
        r = reg(ev, "a@x.de")
        with self.assertCode("not_pending"):
            services.decide_pending(r, accept=True, actor=None)

    def unverified_pending(self):
        ev, q = self.review_event()
        ev.require_email_verification = True
        ev.save()
        r = reg(ev, "a@x.de")
        self.assertEqual(r.status, PENDING)
        self.assertIsNone(r.email_verified_at)
        return r

    def test_accept_unverified_raises(self):
        r = self.unverified_pending()
        with self.assertCode("unverified"):
            services.decide_pending(r, accept=True, actor=None)
        r.refresh_from_db()
        self.assertEqual(r.status, PENDING)
        self.assertEqual(kinds(r), ["registered"])

    def test_reject_unverified_allowed(self):
        r = self.unverified_pending()
        r = services.decide_pending(r, accept=False, actor=None)
        self.assertEqual(r.status, REJECTED)


class ReleaseTests(Base):
    def test_release_moves_free_early_seats(self):
        t = now()
        ev = make_event(require_email_verification=False)
        general = ev.quotas.get()
        early = make_quota(
            ev,
            name="Frühbucher",
            seats=5,
            closes_at=t + timedelta(days=7),
            release_to=general,
            release_at=t + timedelta(days=7),
        )
        reg(ev, "a@x.de", now=t)
        reg(ev, "b@x.de", now=t)
        self.assertEqual(early.registrations.count(), 2)
        later = t + timedelta(days=8)
        self.assertEqual(services.release_quotas(now=later), 3)
        early.refresh_from_db()
        general.refresh_from_db()
        self.assertEqual(early.seats, 2)
        self.assertEqual(general.seats, 13)
        self.assertEqual(early.released_at, later)
        self.assertEqual(services.release_quotas(now=later + timedelta(hours=1)), 0)
        general.refresh_from_db()
        self.assertEqual(general.seats, 13)

    def test_release_clamps_auto_limit_to_remaining_seats(self):
        t = now()
        ev = make_event(require_email_verification=False)
        general = ev.quotas.get()
        early = make_quota(
            ev, name="Frühbucher", seats=5,
            acceptance=Quota.Acceptance.AUTO_UNTIL, auto_limit=4,
            closes_at=t + timedelta(days=1),
            release_to=general, release_at=t + timedelta(days=1),
        )
        other = make_quota(
            ev, name="Spät", seats=5, acceptance=Quota.Acceptance.AUTO_UNTIL,
            auto_limit=1, release_to=general, release_at=t + timedelta(days=1),
        )
        reg(ev, "a@x.de", now=t)
        reg(ev, "b@x.de", now=t)
        self.assertEqual(services.release_quotas(now=t + timedelta(days=2)), 3 + 5)
        early.refresh_from_db()
        other.refresh_from_db()
        general.refresh_from_db()
        self.assertEqual((early.seats, early.auto_limit), (2, 2))
        self.assertEqual((other.seats, other.auto_limit), (0, 0))
        self.assertEqual((general.seats, general.auto_limit), (18, None))

    def test_release_promotes_waiters(self):
        t = now()
        ev = make_event(require_email_verification=False)
        general = ev.quotas.get()
        general.seats = 0
        general.save()
        make_quota(
            ev, name="Frühbucher", seats=1, access=Quota.Access.CODE,
            release_to=general, release_at=t + timedelta(days=1),
        )
        w = reg(ev, "w@x.de", now=t)
        self.assertEqual(w.status, WAITLISTED)
        self.assertEqual(services.release_quotas(now=t + timedelta(days=2)), 1)
        w.refresh_from_db()
        self.assertEqual(w.status, CONFIRMED)

    def test_release_skips_not_due_and_cancelled_events(self):
        t = now()
        ev = make_event()
        general = ev.quotas.get()
        future = make_quota(ev, release_to=general, release_at=t + timedelta(days=3))
        ev2 = make_event(status=Event.Status.CANCELLED)
        q2 = make_quota(ev2, release_to=ev2.quotas.first(), release_at=t - timedelta(days=1))
        self.assertEqual(services.release_quotas(now=t), 0)
        future.refresh_from_db()
        q2.refresh_from_db()
        self.assertIsNone(future.released_at)
        self.assertIsNone(q2.released_at)
        self.assertEqual(q2.seats, 10)


class ExpireTests(Base):
    def test_expire_unverified_frees_seat(self):
        ev, q = self.one_seat_event(require_email_verification=True)
        t0 = now()
        a = reg(ev, "a@x.de", now=t0)
        b = reg(ev, "b@x.de", now=t0 + timedelta(minutes=1))
        services.verify(b, now=t0 + timedelta(minutes=2))
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(hours=23)), 0)
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(hours=25)), 1)
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertEqual(a.status, CANCELLED)
        entry = a.timeline.last()
        self.assertEqual((entry.kind, entry.data), ("expired", {"from": CONFIRMED}))
        self.assertEqual(b.status, CONFIRMED)

    def test_verified_and_optional_not_expired(self):
        t0 = now()
        ev = make_event()
        services.verify(reg(ev, "a@x.de", now=t0), now=t0)
        reg(make_event(require_email_verification=False), "a@x.de", now=t0)
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(days=3)), 0)


class CancelEventTests(Base):
    def test_cancel_event_cancels_all_active(self):
        user = get_user_model().objects.create_user(username="orga")
        ev, q = self.one_seat_event()
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        c = reg(ev, "c@x.de")
        services.cancel(c)
        self.assertEqual(services.cancel_event(ev, actor=user), 2)
        ev.refresh_from_db()
        self.assertEqual(ev.status, Event.Status.CANCELLED)
        for r, old in ((a, CONFIRMED), (b, WAITLISTED)):
            r.refresh_from_db()
            self.assertEqual(r.status, CANCELLED)
            entry = r.timeline.last()
            self.assertEqual((entry.kind, entry.data), ("event_cancelled", {"from": old}))
            self.assertEqual(entry.actor, user)
        c.refresh_from_db()
        self.assertEqual(kinds(c), ["registered", "cancelled_by_participant"])
        with self.assertCode("not_cancellable"):
            services.cancel_event(ev, actor=user)

    def test_cancel_event_on_ended_not_allowed(self):
        for status in ("ended", "cancelled"):
            ev = make_event(status=status)
            with self.subTest(status=status), self.assertCode("not_cancellable"):
                services.cancel_event(ev, actor=None)
            ev.refresh_from_db()
            self.assertEqual(ev.status, status)
        for status in ("draft", "published", "paused"):
            ev = make_event(status=status)
            with self.subTest(status=status):
                self.assertEqual(services.cancel_event(ev, actor=None), 0)

    def test_cancel_event_does_not_return_personal_code(self):
        ev = make_event(require_email_verification=False)
        vip = make_quota(ev, access="code", seats=2)
        (code,) = generate(vip, kind="personal")
        reg(ev, "v@x.de", code=code.code)
        services.cancel_event(ev, actor=None)
        code.refresh_from_db()
        self.assertEqual(code.uses, 1)


class CodeReturnTests(Base):
    def setUp(self):
        self.ev = make_event(require_email_verification=False)
        self.vip = make_quota(self.ev, access="code", seats=5)

    def test_cancel_returns_personal_code(self):
        (personal,) = generate(self.vip, kind="personal")
        r = reg(self.ev, "v@x.de", code=personal.code)
        services.cancel(r)
        personal.refresh_from_db()
        self.assertEqual(personal.uses, 0)
        entry = r.timeline.last()
        self.assertEqual(
            entry.data, {"from": CONFIRMED, "code_returned": True}
        )
        again = reg(self.ev, "v@x.de", code=personal.code)
        self.assertEqual(again.invite_code, personal)

        (shared,) = generate(self.vip, kind="shared", max_uses=1)
        r = reg(self.ev, "s@x.de", code=shared.code)
        services.cancel(r)
        shared.refresh_from_db()
        self.assertEqual(shared.uses, 1)
        self.assertNotIn("code_returned", r.timeline.last().data)
        with self.assertCode("code_used_up"):
            reg(self.ev, "s@x.de", code=shared.code)

    def test_team_cancel_returns_personal_code(self):
        (personal,) = generate(self.vip, kind="personal")
        r = reg(self.ev, "v@x.de", code=personal.code)
        services.cancel(r, by_participant=False)
        personal.refresh_from_db()
        self.assertEqual(personal.uses, 0)
        self.assertEqual(
            r.timeline.last().data,
            {"from": CONFIRMED, "to": CANCELLED, "code_returned": True},
        )

    def test_return_never_below_zero(self):
        (personal,) = generate(self.vip, kind="personal")
        r = reg(self.ev, "v@x.de", code=personal.code)
        type(personal).objects.filter(pk=personal.pk).update(uses=0)
        services.cancel(r)
        personal.refresh_from_db()
        self.assertEqual(personal.uses, 0)

    def test_expiry_returns_personal_code(self):
        ev = make_event()
        vip = make_quota(ev, access="code", seats=5)
        (personal,) = generate(vip, kind="personal")
        t0 = now()
        r = reg(ev, "v@x.de", code=personal.code, now=t0)
        self.assertEqual(services.expire_unverified(now=t0 + timedelta(hours=25)), 1)
        personal.refresh_from_db()
        self.assertEqual(personal.uses, 0)
        self.assertEqual(
            r.timeline.last().data, {"from": CONFIRMED, "code_returned": True}
        )


class PromoteManuallyTests(Base):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="orga")

    def full_event(self, **kw):
        ev, q = self.one_seat_event(**kw)
        a = reg(ev, "a@x.de")
        b = reg(ev, "b@x.de")
        self.assertEqual((a.status, b.status), (CONFIRMED, WAITLISTED))
        return ev, q, a, b

    def test_no_seat(self):
        ev, q, a, b = self.full_event()
        with self.assertCode("no_seat"):
            services.promote_manually(b, actor=self.user)
        b.refresh_from_db()
        self.assertEqual(b.status, WAITLISTED)
        self.assertEqual(kinds(b), ["registered"])

    def test_no_seat_when_quota_closed_when_full(self):
        ev, q, a, b = self.full_event()
        Quota.objects.filter(pk=q.pk).update(when_full=Quota.WhenFull.CLOSED)
        with self.assertCode("no_seat"):
            services.promote_manually(b, actor=self.user)

    def test_ignores_cutoff_but_uses_decide_rule(self):
        ev, q, a, b = self.full_event(promote_until_hours_before=24)
        Quota.objects.filter(pk=q.pk).update(seats=2, acceptance=Quota.Acceptance.REVIEW)
        t = ev.starts_at - timedelta(hours=2)
        b = services.promote_manually(b, actor=self.user, now=t)
        self.assertEqual(b.status, PENDING)
        self.assertEqual(b.status_changed_at, t)
        entry = b.timeline.last()
        self.assertEqual(entry.kind, "status_changed")
        self.assertEqual(entry.data, {"from": WAITLISTED, "to": PENDING, "manual": True})
        self.assertEqual(entry.actor, self.user)

    def test_confirms_and_overtakes_bigger_waiter(self):
        ev, q = self.one_seat_event(max_companions=3)
        reg(ev, "a@x.de")
        big = reg(ev, "big@x.de", companions=2)
        small = reg(ev, "small@x.de")
        Quota.objects.filter(pk=q.pk).update(seats=2)
        small = services.promote_manually(small, actor=self.user)
        self.assertEqual(small.status, CONFIRMED)
        big.refresh_from_db()
        self.assertEqual(big.status, WAITLISTED)

    def test_only_from_waitlisted(self):
        ev, q, a, b = self.full_event()
        with self.assertCode("not_waitlisted"):
            services.promote_manually(a, actor=self.user)

    def test_unverified(self):
        ev, q, a, b = self.full_event()
        Event.objects.filter(pk=ev.pk).update(require_email_verification=True)
        Quota.objects.filter(pk=q.pk).update(seats=2)
        b.email_verified_at = None
        b.save(update_fields=["email_verified_at"])
        with self.assertCode("unverified"):
            services.promote_manually(b, actor=self.user)

    def test_not_after_start(self):
        ev, q, a, b = self.full_event()
        Quota.objects.filter(pk=q.pk).update(seats=2)
        with self.assertCode("event_started"):
            services.promote_manually(b, actor=self.user, now=ev.starts_at)


class UniRuleQuotaTests(Base):
    def waitlisted_quota(self, **kw):
        ev, q = self.one_seat_event()
        reg(ev, "a@x.de")
        waiter = reg(ev, "b@x.de")
        self.assertEqual(waiter.status, WAITLISTED)
        # Uni-only quotas are invisible to a plain sign-up, so the rule is
        # applied after the waitlist exists.
        for field, value in kw.items():
            setattr(q, field, value)
        q.save()
        return ev, q

    def test_switch_to_uni_only_refused_with_waitlist(self):
        _, q = self.waitlisted_quota()
        with self.assertCode("quota_has_waitlist"):
            services.update_quota(q, {"uni_only": True}, actor=None)
        q.refresh_from_db()
        self.assertFalse(q.uni_only)

    def test_change_uni_rule_refused_with_waitlist(self):
        _, q = self.waitlisted_quota(
            uni_only=True, uni_all_accounts=False, uni_claim_key="k", uni_claim_values=["a"]
        )
        with self.assertCode("quota_has_waitlist"):
            services.update_quota(q, {"uni_claim_values": ["b"]}, actor=None)
        with self.assertCode("quota_has_waitlist"):
            services.update_quota(q, {"uni_all_accounts": True}, actor=None)
        q = services.update_quota(q, {"seats": 1, "name": "Neu"}, actor=None)
        self.assertEqual(q.name, "Neu")
        # Switching the rule off is fine: nobody is shut out by it.
        q = services.update_quota(q, {"uni_only": False}, actor=None)
        self.assertFalse(q.uni_only)

    def test_switch_to_uni_only_allowed_with_confirmed(self):
        ev, q = self.one_seat_event()
        r = reg(ev, "a@x.de")
        q = services.update_quota(q, {"uni_only": True}, actor=None)
        r.refresh_from_db()
        self.assertTrue(q.uni_only)
        self.assertEqual((r.status, r.quota_id), (CONFIRMED, q.pk))

    def test_copy_event_copies_uni_rule(self):
        ev, q = self.one_seat_event()
        Quota.objects.filter(pk=q.pk).update(
            uni_only=True, uni_all_accounts=False, uni_claim_key="k", uni_claim_values=["a", "b"]
        )
        copy = services.copy_event(ev, actor=get_user_model().objects.create_user(username="orga"))
        c = copy.quotas.get()
        self.assertEqual(
            (c.uni_only, c.uni_all_accounts, c.uni_claim_key, c.uni_claim_values),
            (True, False, "k", ["a", "b"]),
        )


class AddNoteTests(Base):
    def test_note_is_stripped_and_attributed(self):
        user = get_user_model().objects.create_user(username="orga")
        r = reg(make_event(require_email_verification=False), "a@x.de")
        entry = services.add_note(r, text="  Rollstuhl  ", actor=user)
        self.assertEqual(entry.kind, "note")
        self.assertEqual(entry.data, {"text": "Rollstuhl"})
        self.assertEqual(entry.actor, user)
        r.refresh_from_db()
        self.assertEqual(r.status, CONFIRMED)

    def test_invalid_note(self):
        r = reg(make_event(require_email_verification=False), "a@x.de")
        for text in ("", "   ", "x" * 2001, None, 5):
            with self.assertCode("invalid_note"):
                services.add_note(r, text=text, actor=None)
        self.assertEqual(kinds(r), ["registered"])
        services.add_note(r, text="x" * 2000, actor=None)
