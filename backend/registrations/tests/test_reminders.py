# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import UTC, datetime, timedelta

from django.test import TestCase

from events.models import Event
from events.testing import make_event
from registrations import reminders
from registrations.models import Registration, TimelineEntry
from registrations.services import register

START = datetime(2026, 12, 20, 10, 0, tzinfo=UTC)


def before(days, hours=0):
    return START - timedelta(days=days, hours=hours)


def make(**kw):
    kw.setdefault("starts_at", START)
    kw.setdefault("ends_at", START + timedelta(hours=3))
    kw.setdefault("require_email_verification", False)
    return make_event(**kw)


def reg(ev, email="a@x.de", at=None, **kw):
    r = register(
        ev, email=email, first_name="A", last_name="Test", answers={}, language="de", now=at or before(20)
    )
    if kw:
        Registration.objects.filter(pk=r.pk).update(**kw)
    r.refresh_from_db()
    return r


def sent(r):
    return sorted(
        t.data["days"]
        for t in TimelineEntry.objects.filter(
            registration=r, kind=TimelineEntry.Kind.REMINDER
        )
    )


class ReminderTests(TestCase):
    def test_seven_days_then_idempotent_then_one_day(self):
        ev = make()
        r = reg(ev)
        self.assertEqual(reminders.send_reminders(now=before(8)), 0)
        self.assertEqual(reminders.send_reminders(now=before(7)), 1)
        self.assertEqual(sent(r), [7])
        self.assertEqual(reminders.send_reminders(now=before(7, -1)), 0)
        self.assertEqual(reminders.send_reminders(now=before(1)), 1)
        self.assertEqual(sent(r), [1, 7])
        self.assertEqual(reminders.send_reminders(now=before(0, 1)), 0)

    def test_tick_off_for_a_week_sends_only_the_one_day_reminder(self):
        ev = make()
        r = reg(ev)
        self.assertEqual(reminders.send_reminders(now=before(1)), 1)
        self.assertEqual(sent(r), [1])
        self.assertEqual(reminders.send_reminders(now=before(0, 12)), 0)
        self.assertEqual(sent(r), [1])

    def test_confirmed_three_days_before_gets_no_seven_day_reminder(self):
        ev = make()
        r = reg(ev, at=before(3), status_changed_at=before(3))
        self.assertEqual(reminders.send_reminders(now=before(2)), 0)
        self.assertEqual(sent(r), [])
        self.assertEqual(reminders.send_reminders(now=before(1)), 1)
        self.assertEqual(sent(r), [1])

    def test_verification_after_reminder_time_counts_as_confirmation(self):
        ev = make(require_email_verification=True)
        r = reg(ev, email_verified_at=before(3))
        self.assertEqual(reminders.send_reminders(now=before(2)), 0)
        self.assertEqual(sent(r), [])

    def test_open_attendance_at_reminder_time_skips_it(self):
        ev = make(reminder_days=[3, 1], attendance_enabled=True)
        open_ = reg(
            ev, "o@x.de", attendance_requested_at=before(5), attendance_due_at=before(0, 2)
        )
        early = reg(
            ev, "e@x.de", attendance_requested_at=before(5),
            attendance_due_at=before(0, 2), attendance_confirmed_at=before(4),
        )
        late = reg(
            ev, "l@x.de", attendance_requested_at=before(5),
            attendance_due_at=before(0, 2), attendance_confirmed_at=before(2),
        )
        self.assertEqual(reminders.send_reminders(now=before(3)), 1)
        self.assertEqual(sent(open_), [])
        self.assertEqual(sent(early), [3])
        self.assertEqual(sent(late), [])
        self.assertEqual(reminders.send_reminders(now=before(1)), 2)
        self.assertEqual(sent(early), [1, 3])
        self.assertEqual(sent(open_), [])
        self.assertEqual(sent(late), [1])

    def test_request_without_deadline_does_not_skip_reminder(self):
        ev = make(reminder_days=[3], attendance_enabled=True)
        r = reg(ev, "o@x.de", attendance_requested_at=before(5))
        self.assertEqual(reminders.send_reminders(now=before(3)), 1)
        self.assertEqual(sent(r), [3])

    def test_nothing_for_ineligible(self):
        ev = make(reminder_days=[])
        reg(ev)
        self.assertEqual(reminders.send_reminders(now=before(1)), 0)

        draft = make()
        reg_draft = reg(draft)
        Event.objects.filter(pk=draft.pk).update(status=Event.Status.DRAFT)
        self.assertEqual(reminders.send_reminders(now=before(1)), 0)
        self.assertEqual(sent(reg_draft), [])

        ev2 = make()
        waiting = reg(ev2, "w@x.de", status="waitlisted")
        cancelled = reg(ev2, "c@x.de", status="cancelled")
        self.assertEqual(reminders.send_reminders(now=before(1)), 0)
        self.assertEqual(sent(waiting) + sent(cancelled), [])

        ev3 = make(require_email_verification=True)
        unverified = reg(ev3)
        self.assertEqual(reminders.send_reminders(now=before(1)), 0)
        self.assertEqual(sent(unverified), [])

    def test_no_reminder_after_start(self):
        ev = make()
        reg(ev)
        self.assertEqual(reminders.send_reminders(now=START), 0)

    def test_shifted_start_does_not_repeat_seven_day_reminder(self):
        ev = make()
        r = reg(ev)
        self.assertEqual(reminders.send_reminders(now=before(7)), 1)
        ev.starts_at = START + timedelta(days=7)
        ev.ends_at = ev.starts_at + timedelta(hours=3)
        ev.save()
        self.assertEqual(reminders.send_reminders(now=START), 0)
        self.assertEqual(sent(r), [7])

    def test_limit(self):
        ev = make()
        for i in range(3):
            reg(ev, f"p{i}@x.de")
        self.assertEqual(reminders.send_reminders(now=before(7), limit=2), 2)
        self.assertEqual(reminders.send_reminders(now=before(7), limit=2), 1)

    def test_due_reminder_is_pure_candidate_selection(self):
        ev = make()
        r = reg(ev)
        self.assertIsNone(reminders.due_reminder(r, ev, before(8)))
        self.assertEqual(reminders.due_reminder(r, ev, before(7)), 7)
        self.assertEqual(reminders.due_reminder(r, ev, before(3)), 7)
        self.assertEqual(reminders.due_reminder(r, ev, before(1)), 1)
        self.assertIsNone(reminders.due_reminder(r, ev, START))

    def test_timeline_creates_pending_mail_key(self):
        # Every reminder is a timeline entry (the mail is derived from it).
        ev = make()
        reg(ev)
        reminders.send_reminders(now=before(7))
        self.assertEqual(
            TimelineEntry.objects.filter(kind=TimelineEntry.Kind.REMINDER).count(), 1
        )
