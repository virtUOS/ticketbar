# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest import TestCase

from django.contrib.auth import get_user_model
from django.test import TestCase as DjangoTestCase
from django.utils.timezone import now as real_now

from events.testing import make_event
from mailing.models import SentMail
from registrations import attendance, services
from registrations.engine.status import CANCELLED, CONFIRMED
from registrations.models import TimelineEntry
from registrations.services import RegistrationError, register

START = datetime(2026, 12, 10, 10, 0, tzinfo=UTC)


def stub(**kw):
    values = dict(
        starts_at=START,
        attendance_enabled=True,
        attendance_request_days=5,
        attendance_deadline_days=2,
        promote_until_hours_before=None,
    )
    values.update(kw)
    return SimpleNamespace(**values)


def at(day, hour=10):
    return datetime(2026, 12, day, hour, 0, tzinfo=UTC)


class TimeHelperTests(TestCase):
    def test_request_and_deadline(self):
        e = stub()
        self.assertEqual(attendance.request_time(e), at(5))
        self.assertEqual(attendance.event_deadline(e), at(8))

    def test_late_due(self):
        e = stub()
        self.assertEqual(attendance.late_due(e, at(7), 48), at(9))
        self.assertIsNone(attendance.late_due(e, at(8, 11), 48))
        self.assertEqual(attendance.late_due(e, at(4, 0), 24), at(8))

    def test_disabled(self):
        e = stub(attendance_enabled=False)
        self.assertIsNone(attendance.request_time(e))
        self.assertIsNone(attendance.event_deadline(e))
        self.assertIsNone(attendance.late_due(e, at(4), 24))
        self.assertFalse(attendance.request_window_open(e, at(6)))

    def test_reminder_time(self):
        self.assertEqual(attendance.reminder_time(stub(), 7), at(3))

    def test_request_window_open(self):
        e = stub()
        self.assertFalse(attendance.request_window_open(e, at(5, 9)))
        self.assertTrue(attendance.request_window_open(e, at(5, 10)))
        self.assertTrue(attendance.request_window_open(e, at(10, 9)))
        self.assertFalse(attendance.request_window_open(e, at(10, 10)))

    def test_deadline_after_promote_cutoff(self):
        self.assertTrue(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=72)))
        self.assertFalse(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=24)))
        self.assertFalse(attendance.deadline_after_promote_cutoff(stub(promote_until_hours_before=None)))


def reg(ev, email, **kw):
    kw.setdefault("answers", {})
    kw.setdefault("language", "de")
    kw.setdefault("first_name", email.split("@")[0])
    kw.setdefault("last_name", "Test")
    return register(ev, email=email, **kw)


def att_event(**kw):
    """Starts in 10 days; request 5 days before, deadline 2 days before."""
    start = real_now().replace(microsecond=0) + timedelta(days=10)
    kw.setdefault("starts_at", start)
    kw.setdefault("ends_at", kw["starts_at"] + timedelta(hours=3))
    kw.setdefault("attendance_enabled", True)
    kw.setdefault("require_email_verification", False)
    return make_event(**kw)


def full_event(**kw):
    ev = att_event(**kw)
    q = ev.quotas.get()
    q.seats = 1
    q.save()
    return ev


def waiter_promoted(ev, now):
    """Fill the single seat, queue a waiter, cancel the first; return the waiter."""
    first = reg(ev, "a@x.de", now=now - timedelta(days=9))
    waiter = reg(ev, "b@x.de", now=now - timedelta(days=9))
    assert waiter.status == "waitlisted"
    services.cancel(first, now=now)
    waiter.refresh_from_db()
    return waiter


class ConfirmHookTests(DjangoTestCase):
    def test_promotion_in_window_sets_deadline(self):
        ev = full_event()
        now = ev.starts_at - timedelta(days=4)
        w = waiter_promoted(ev, now)
        self.assertEqual(w.status, CONFIRMED)
        self.assertEqual(w.attendance_requested_at, now)
        self.assertEqual(w.attendance_due_at, attendance.event_deadline(ev))
        self.assertIsNone(w.attendance_confirmed_at)

    def test_promotion_one_day_before_start_needs_no_confirmation(self):
        ev = full_event()
        now = ev.starts_at - timedelta(days=1)
        w = waiter_promoted(ev, now)
        self.assertEqual(w.status, CONFIRMED)
        self.assertIsNone(w.attendance_due_at)
        self.assertIsNone(w.attendance_requested_at)

    def test_promotion_before_window_sets_nothing(self):
        ev = full_event()
        w = waiter_promoted(ev, ev.starts_at - timedelta(days=8))
        self.assertEqual(w.status, CONFIRMED)
        self.assertIsNone(w.attendance_requested_at)
        self.assertIsNone(w.attendance_due_at)
        self.assertIsNone(w.attendance_confirmed_at)

    def test_promotion_with_feature_off_sets_nothing(self):
        ev = full_event(attendance_enabled=False)
        w = waiter_promoted(ev, ev.starts_at - timedelta(days=4))
        self.assertIsNone(w.attendance_due_at)
        self.assertIsNone(w.attendance_requested_at)

    def test_direct_confirmed_in_window_counts_as_confirmed(self):
        ev = att_event()
        now = ev.starts_at - timedelta(days=4)
        r = reg(ev, "a@x.de", now=now)
        self.assertEqual(r.status, CONFIRMED)
        self.assertEqual(r.attendance_confirmed_at, now)
        self.assertIsNone(r.attendance_due_at)
        self.assertIsNone(r.attendance_requested_at)

    def test_direct_confirmed_before_window_sets_nothing(self):
        ev = att_event()
        r = reg(ev, "a@x.de", now=ev.starts_at - timedelta(days=8))
        self.assertIsNone(r.attendance_confirmed_at)

    def test_verification_in_window_counts_as_confirmed(self):
        ev = att_event(require_email_verification=True)
        now = ev.starts_at - timedelta(days=4)
        r = reg(ev, "a@x.de", now=now)
        self.assertEqual(r.status, CONFIRMED)
        self.assertIsNone(r.attendance_confirmed_at)
        later = now + timedelta(hours=1)
        r = services.verify(r, now=later)
        self.assertEqual(r.attendance_confirmed_at, later)

    def test_verification_before_window_sets_nothing(self):
        ev = att_event(require_email_verification=True)
        now = ev.starts_at - timedelta(days=8)
        r = services.verify(reg(ev, "a@x.de", now=now), now=now)
        self.assertIsNone(r.attendance_confirmed_at)

    def test_promote_manually_in_window_sets_deadline(self):
        ev = full_event()
        now = ev.starts_at - timedelta(days=4)
        reg(ev, "a@x.de", now=now - timedelta(days=1))
        w = reg(ev, "b@x.de", now=now - timedelta(days=1))
        q = ev.quotas.get()
        q.seats = 2
        q.save()
        user = get_user_model().objects.create(username="u")
        w = services.promote_manually(w, actor=user, now=now)
        self.assertEqual(w.status, CONFIRMED)
        self.assertEqual(w.attendance_requested_at, now)
        self.assertEqual(w.attendance_due_at, attendance.event_deadline(ev))

    def test_decide_pending_accept_in_window_sets_deadline(self):
        ev = att_event()
        q = ev.quotas.get()
        q.acceptance = q.Acceptance.REVIEW
        q.save()
        now = ev.starts_at - timedelta(days=4)
        r = reg(ev, "a@x.de", now=now)
        self.assertEqual(r.status, "pending")
        user = get_user_model().objects.create(username="u")
        r = services.decide_pending(r, accept=True, actor=user, now=now)
        self.assertEqual(r.attendance_due_at, attendance.event_deadline(ev))
        self.assertEqual(r.attendance_requested_at, now)


class ConfirmAttendanceTests(DjangoTestCase):
    def setUp(self):
        self.ev = att_event()
        self.now = self.ev.starts_at - timedelta(days=4)
        self.r = reg(self.ev, "a@x.de", now=self.ev.starts_at - timedelta(days=8))

    def test_confirms_with_one_timeline_entry_and_no_mail(self):
        user = get_user_model().objects.create(username="u")
        r = services.confirm_attendance(self.r, actor=user, now=self.now)
        self.assertEqual(r.attendance_confirmed_at, self.now)
        entries = TimelineEntry.objects.filter(
            registration=r, kind=TimelineEntry.Kind.ATTENDANCE_CONFIRMED
        )
        self.assertEqual(entries.count(), 1)
        self.assertEqual(entries.get().actor, user)
        self.assertEqual(SentMail.objects.count(), 0)

    def test_second_call_not_confirmable(self):
        services.confirm_attendance(self.r, now=self.now)
        with self.assertRaises(RegistrationError) as cm:
            services.confirm_attendance(self.r, now=self.now)
        self.assertEqual(cm.exception.code, "not_confirmable")

    def test_cancelled_not_confirmable(self):
        services.cancel(self.r, now=self.now)
        with self.assertRaises(RegistrationError) as cm:
            services.confirm_attendance(self.r, now=self.now)
        self.assertEqual(cm.exception.code, "not_confirmable")
        self.r.refresh_from_db()
        self.assertEqual(self.r.status, CANCELLED)

    def test_after_start_not_confirmable(self):
        with self.assertRaises(RegistrationError) as cm:
            services.confirm_attendance(self.r, now=self.ev.starts_at)
        self.assertEqual(cm.exception.code, "not_confirmable")

    def test_unverified_mail_not_confirmable(self):
        ev = att_event(require_email_verification=True)
        r = reg(ev, "c@x.de", now=ev.starts_at - timedelta(days=8))
        with self.assertRaises(RegistrationError) as cm:
            services.confirm_attendance(r, now=ev.starts_at - timedelta(days=4))
        self.assertEqual(cm.exception.code, "not_confirmable")


class EventChangeTests(DjangoTestCase):
    def open_registration(self, ev, email, now):
        r = reg(ev, email, now=ev.starts_at - timedelta(days=8))
        r.attendance_requested_at = now
        r.attendance_due_at = attendance.event_deadline(ev)
        r.save()
        return r

    def test_switching_off_clears_open_deadlines_only(self):
        ev = att_event()
        user = get_user_model().objects.create(username="u")
        now = ev.starts_at - timedelta(days=4)
        open_r = self.open_registration(ev, "a@x.de", now)
        done = self.open_registration(ev, "b@x.de", now)
        done.attendance_confirmed_at = now
        done.save()
        services.update_event(ev, {"attendance_enabled": False}, actor=user)
        open_r.refresh_from_db()
        done.refresh_from_db()
        self.assertIsNone(open_r.attendance_due_at)
        self.assertIsNone(open_r.attendance_requested_at)
        self.assertEqual(done.attendance_due_at, attendance.event_deadline(ev))
        self.assertEqual(done.attendance_requested_at, now)
        self.assertEqual(done.attendance_confirmed_at, now)
        services.update_event(ev, {"attendance_enabled": True}, actor=user)
        open_r.refresh_from_db()
        self.assertIsNone(open_r.attendance_requested_at)
        self.assertIsNone(open_r.attendance_due_at)

    def test_moving_start_recomputes_open_deadline(self):
        ev = att_event()
        user = get_user_model().objects.create(username="u")
        r = self.open_registration(ev, "a@x.de", ev.starts_at - timedelta(days=4))
        new_start = ev.starts_at + timedelta(days=3)
        ev = services.update_event(
            ev, {"starts_at": new_start, "ends_at": new_start + timedelta(hours=3)}, actor=user
        )
        r.refresh_from_db()
        self.assertEqual(r.attendance_due_at, new_start - timedelta(days=2))

    def test_moving_start_close_drops_deadline(self):
        ev = att_event()
        user = get_user_model().objects.create(username="u")
        r = self.open_registration(ev, "a@x.de", ev.starts_at - timedelta(days=4))
        new_start = real_now() + timedelta(hours=10)
        services.update_event(
            ev, {"starts_at": new_start, "ends_at": new_start + timedelta(hours=3)}, actor=user
        )
        r.refresh_from_db()
        self.assertIsNone(r.attendance_due_at)
        # without a deadline the request no longer counts as open
        self.assertIsNone(r.attendance_requested_at)


def kinds(r):
    return list(r.timeline.order_by("id").values_list("kind", flat=True))


class RequestAttendanceTests(DjangoTestCase):
    K = TimelineEntry.Kind

    def setUp(self):
        self.ev = att_event()
        self.r = reg(self.ev, "a@x.de", now=self.ev.starts_at - timedelta(days=9))

    def day(self, days_before, hours=0):
        return self.ev.starts_at - timedelta(days=days_before) + timedelta(hours=hours)

    def test_request_on_day_5_uses_event_deadline_once(self):
        now = self.day(5)
        self.assertEqual(services.request_attendance(now=now), 1)
        self.r.refresh_from_db()
        self.assertEqual(self.r.attendance_requested_at, now)
        self.assertEqual(self.r.attendance_due_at, attendance.event_deadline(self.ev))
        entry = self.r.timeline.get(kind=self.K.ATTENDANCE_REQUESTED)
        self.assertEqual(entry.data, {"due_at": self.r.attendance_due_at.isoformat()})
        self.assertEqual(services.request_attendance(now=now + timedelta(hours=1)), 0)
        self.assertEqual(self.r.timeline.filter(kind=self.K.ATTENDANCE_REQUESTED).count(), 1)

    def test_before_window_nothing(self):
        self.assertEqual(services.request_attendance(now=self.day(6)), 0)

    def test_enabled_late_gets_48_hours(self):
        now = self.day(2, -12)
        self.assertEqual(services.request_attendance(now=now), 1)
        self.r.refresh_from_db()
        self.assertEqual(self.r.attendance_due_at, now + timedelta(hours=48))

    def test_enabled_too_late_no_request(self):
        self.assertEqual(services.request_attendance(now=self.day(1)), 0)
        self.r.refresh_from_db()
        self.assertIsNone(self.r.attendance_requested_at)
        self.assertEqual(kinds(self.r), [self.K.REGISTERED])

    def test_late_confirmation_without_obligation_not_requested_again(self):
        self.r.attendance_requested_at = self.day(1)
        self.r.save()
        self.assertEqual(services.request_attendance(now=self.day(0, -12)), 0)

    def test_draft_and_paused_no_request(self):
        for status in ("draft", "paused"):
            self.ev.status = status
            self.ev.save()
            self.assertEqual(services.request_attendance(now=self.day(5)), 0)

    def test_disabled_no_request(self):
        self.ev.attendance_enabled = False
        self.ev.save()
        self.assertEqual(services.request_attendance(now=self.day(5)), 0)

    def test_unverified_mail_no_request(self):
        ev = att_event(require_email_verification=True)
        r = reg(ev, "c@x.de", now=ev.starts_at - timedelta(days=9))
        now = ev.starts_at - timedelta(days=5)
        services.request_attendance(now=now)
        r.refresh_from_db()
        self.assertIsNone(r.attendance_requested_at)
        services.verify(r, now=ev.starts_at - timedelta(days=9))
        services.request_attendance(now=now)
        r.refresh_from_db()
        self.assertEqual(r.attendance_requested_at, now)

    def test_already_confirmed_and_waitlisted_skipped(self):
        self.r.attendance_confirmed_at = self.day(6)
        self.r.save()
        ev = full_event()
        reg(ev, "a@x.de", now=ev.starts_at - timedelta(days=9))
        w = reg(ev, "b@x.de", now=ev.starts_at - timedelta(days=9))
        self.assertEqual(w.status, "waitlisted")
        self.assertEqual(
            services.request_attendance(now=ev.starts_at - timedelta(days=5)), 1
        )


class NudgeAttendanceTests(DjangoTestCase):
    K = TimelineEntry.Kind

    def setUp(self):
        self.ev = att_event()
        self.r = reg(self.ev, "a@x.de", now=self.ev.starts_at - timedelta(days=9))
        self.due = attendance.event_deadline(self.ev)
        services.request_attendance(now=self.ev.starts_at - timedelta(days=5))

    def nudges(self):
        return self.r.timeline.filter(kind=self.K.ATTENDANCE_NUDGED).count()

    def test_nudges_once_24h_before_deadline(self):
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=25)), 0)
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=24)), 1)
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=2)), 0)
        self.assertEqual(self.nudges(), 1)

    def test_not_at_or_after_deadline(self):
        self.assertEqual(services.nudge_attendance(now=self.due), 0)

    def test_no_nudge_when_requested_late(self):
        self.r.attendance_requested_at = self.due - timedelta(hours=47)
        self.r.save()
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=20)), 0)

    def test_no_nudge_after_confirmation(self):
        services.confirm_attendance(self.r, now=self.due - timedelta(hours=30))
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=20)), 0)

    def test_paused_and_cancelled_registration_no_nudge(self):
        self.ev.status = "paused"
        self.ev.save()
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=20)), 0)
        self.ev.status = "published"
        self.ev.save()
        services.cancel(self.r, now=self.due - timedelta(hours=30))
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=20)), 0)

    def test_renewed_request_can_be_nudged_again(self):
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=20)), 1)
        # a new request after the earlier nudge (e.g. attendance switched off and on)
        self.r.refresh_from_db()
        self.r.attendance_requested_at = self.due - timedelta(days=3)
        self.r.save()
        TimelineEntry.objects.filter(registration=self.r, kind=self.K.ATTENDANCE_NUDGED).update(
            created_at=self.due - timedelta(days=4)
        )
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=10)), 1)


class ReleaseAttendanceTests(DjangoTestCase):
    K = TimelineEntry.Kind

    def setUp(self):
        self.ev = full_event()
        self.first = reg(self.ev, "a@x.de", now=self.ev.starts_at - timedelta(days=9))
        self.waiter = reg(self.ev, "b@x.de", now=self.ev.starts_at - timedelta(days=9))
        services.request_attendance(now=self.ev.starts_at - timedelta(days=5))
        self.due = attendance.event_deadline(self.ev)
        # the reminder 24 hours before the deadline went out
        self.assertEqual(services.nudge_attendance(now=self.due - timedelta(hours=24)), 1)

    def test_overdue_released_and_waiter_promoted(self):
        self.assertEqual(self.waiter.status, "waitlisted")
        now = self.due + timedelta(minutes=1)
        self.assertEqual(services.release_overdue_attendance(now=now), 1)
        self.first.refresh_from_db()
        self.waiter.refresh_from_db()
        self.assertEqual(self.first.status, CANCELLED)
        entry = self.first.timeline.get(kind=self.K.ATTENDANCE_RELEASED)
        self.assertEqual(entry.data["from"], CONFIRMED)
        self.assertEqual(self.waiter.status, CONFIRMED)
        # promoted in the same run: late deadline of at least 24 hours
        self.assertEqual(self.waiter.attendance_due_at, now + timedelta(hours=24))
        self.assertEqual(services.release_overdue_attendance(now=now), 0)

    def test_before_deadline_nothing(self):
        self.assertEqual(
            services.release_overdue_attendance(now=self.due - timedelta(minutes=1)), 0
        )

    def test_confirmed_participant_stays(self):
        services.confirm_attendance(self.first, now=self.due - timedelta(minutes=5))
        self.assertEqual(
            services.release_overdue_attendance(now=self.due + timedelta(minutes=1)), 0
        )
        self.first.refresh_from_db()
        self.assertEqual(self.first.status, CONFIRMED)

    def test_paused_event_releases(self):
        self.ev.status = "paused"
        self.ev.save()
        self.assertEqual(
            services.release_overdue_attendance(now=self.due + timedelta(minutes=1)), 1
        )

    def test_cancelled_event_nothing(self):
        self.ev.status = "cancelled"
        self.ev.save()
        self.assertEqual(
            services.release_overdue_attendance(now=self.due + timedelta(minutes=1)), 0
        )

    def test_after_start_nothing(self):
        self.assertEqual(services.release_overdue_attendance(now=self.ev.starts_at), 0)

    def test_personal_code_returned(self):
        from events.models import InviteCode

        code = InviteCode.objects.create(
            quota=self.ev.quotas.get(), code="PERS1234", kind=InviteCode.Kind.PERSONAL, uses=1
        )
        self.first.refresh_from_db()
        self.first.invite_code = code
        self.first.save()
        services.release_overdue_attendance(now=self.due + timedelta(minutes=1))
        code.refresh_from_db()
        self.assertEqual(code.uses, 0)
        entry = self.first.timeline.get(kind=self.K.ATTENDANCE_RELEASED)
        self.assertTrue(entry.data["code_returned"])


class ReleaseWithoutNudgeTests(DjangoTestCase):
    """A deadline only releases the place once the reminder could go out."""

    K = TimelineEntry.Kind

    def setUp(self):
        self.ev = full_event()
        self.first = reg(self.ev, "a@x.de", now=self.ev.starts_at - timedelta(days=9))
        self.waiter = reg(self.ev, "b@x.de", now=self.ev.starts_at - timedelta(days=9))
        services.request_attendance(now=self.ev.starts_at - timedelta(days=5))
        self.due = attendance.event_deadline(self.ev)

    def test_paused_event_without_nudge_moves_deadline(self):
        self.ev.status = "paused"
        self.ev.save()
        now = self.due + timedelta(minutes=1)
        self.assertEqual(services.release_overdue_attendance(now=now), 0)
        self.first.refresh_from_db()
        self.waiter.refresh_from_db()
        self.assertEqual(self.first.status, CONFIRMED)
        self.assertEqual(self.first.attendance_due_at, now + timedelta(hours=24))
        self.assertEqual(self.waiter.status, "waitlisted")
        self.assertFalse(self.first.timeline.filter(kind=self.K.ATTENDANCE_RELEASED).exists())

    def test_missed_nudge_is_sent_then_released_after_new_deadline(self):
        # the tick was down while the reminder was due
        now = self.due + timedelta(hours=3)
        self.assertEqual(services.release_overdue_attendance(now=now), 0)
        self.assertEqual(services.nudge_attendance(now=now), 1)
        self.first.refresh_from_db()
        new_due = now + timedelta(hours=24)
        self.assertEqual(self.first.attendance_due_at, new_due)
        self.assertEqual(
            services.release_overdue_attendance(now=new_due - timedelta(minutes=1)), 0
        )
        self.assertEqual(
            services.release_overdue_attendance(now=new_due + timedelta(minutes=1)), 1
        )
        self.first.refresh_from_db()
        self.waiter.refresh_from_db()
        self.assertEqual(self.first.status, CANCELLED)
        self.assertEqual(self.waiter.status, CONFIRMED)

    def test_late_promotion_released_without_nudge(self):
        services.confirm_attendance(self.first, now=self.due - timedelta(hours=30))
        promoted_at = self.due - timedelta(hours=12)
        services.cancel(self.first, now=promoted_at)
        self.waiter.refresh_from_db()
        self.assertEqual(self.waiter.status, CONFIRMED)
        self.assertEqual(self.waiter.attendance_due_at, promoted_at + timedelta(hours=24))
        now = self.waiter.attendance_due_at + timedelta(minutes=1)
        self.assertEqual(services.release_overdue_attendance(now=now), 1)
        self.waiter.refresh_from_db()
        self.assertEqual(self.waiter.status, CANCELLED)

    def test_moved_deadline_too_close_to_start_drops_obligation(self):
        ev = att_event(attendance_deadline_days=1)
        r = reg(ev, "c@x.de", now=ev.starts_at - timedelta(days=9))
        services.request_attendance(now=ev.starts_at - timedelta(days=5))
        r.refresh_from_db()
        self.assertEqual(r.attendance_due_at, ev.starts_at - timedelta(days=1))
        now = r.attendance_due_at + timedelta(minutes=1)
        self.assertEqual(services.release_overdue_attendance(now=now), 0)
        r.refresh_from_db()
        self.assertEqual(r.status, CONFIRMED)
        self.assertIsNone(r.attendance_due_at)
        self.assertIsNone(r.attendance_requested_at)
