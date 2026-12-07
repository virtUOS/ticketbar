# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

import icalendar
from django.core import mail
from django.test import TestCase

from accounts.testing import make_user
from events.models import Event
from events.testing import make_event, make_quota
from mailing import notify
from registrations import services
from registrations.models import TimelineEntry
from venues.models import Venue

Kind = TimelineEntry.Kind


def ics_of(message):
    (part,) = [
        p for p in message.message().walk() if p.get_content_type() == "text/calendar"
    ]
    cal = icalendar.Calendar.from_ical(part.get_payload(decode=True).decode())
    (vev,) = [c for c in cal.walk() if c.name == "VEVENT"]
    return vev


def has_ics(message):
    return any(p.get_content_type() == "text/calendar" for p in message.message().walk())


class EventChangedTests(TestCase):
    def setUp(self):
        self.actor = make_user()
        self.event = make_event(require_email_verification=False)
        self.event.refresh_from_db()

    def run_commit(self, fn, *args, **kw):
        with self.captureOnCommitCallbacks(execute=True):
            return fn(*args, **kw)

    def reg(self, ev, email, **kw):
        kw.setdefault("answers", {})
        kw.setdefault("language", "de")
        kw.setdefault("first_name", email.split("@")[0])
        kw.setdefault("last_name", "Test")
        return self.run_commit(services.register, ev, email=email, **kw)

    def update(self, ev, **data):
        return self.run_commit(services.update_event, ev, data, actor=self.actor)

    def patch(self, **data):
        return self.update(self.event, **data)

    def test_time_change_mails_confirmed_with_new_sequence(self):
        registration = self.reg(self.event, "a@x.de")
        mail.outbox.clear()
        old_seq = self.event.ics_sequence
        ev = self.patch(starts_at=self.event.starts_at + timedelta(hours=1),
                        ends_at=self.event.ends_at + timedelta(hours=1))
        self.assertEqual(ev.ics_sequence, old_seq + 1)
        (message,) = mail.outbox
        self.assertEqual(message.to, ["a@x.de"])
        self.assertEqual(message.subject, f"Änderung: {self.event.title}")
        self.assertIn("Zeit", message.body)
        self.assertNotIn("Ort:", message.body)
        vev = ics_of(message)
        self.assertEqual(vev["sequence"], ev.ics_sequence)
        self.assertNotIn("status", vev)
        self.assertTrue(str(vev["uid"]).startswith(str(ev.uuid)))
        entry = registration.timeline.get(kind=Kind.EVENT_CHANGED)
        self.assertEqual(
            entry.data, {"changes": ["time"], "sequence": ev.ics_sequence}
        )

    def test_place_and_time_change_lists_both(self):
        self.reg(self.event, "a@x.de")
        mail.outbox.clear()
        venue = Venue.objects.create(organizer=self.event.organizer, name="Aula")
        self.patch(venue=venue, starts_at=self.event.starts_at + timedelta(days=1),
                   ends_at=self.event.ends_at + timedelta(days=1))
        (message,) = mail.outbox
        self.assertIn("Zeit", message.body)
        self.assertIn("Ort", message.body)
        self.assertIn("Aula", message.body)

    def test_title_change_sends_nothing(self):
        self.reg(self.event, "a@x.de")
        mail.outbox.clear()
        self.patch(title="Neuer Titel")
        self.assertEqual(mail.outbox, [])
        self.assertFalse(TimelineEntry.objects.filter(kind=Kind.EVENT_CHANGED).exists())

    def test_draft_event_change_sends_nothing(self):
        self.reg(self.event, "a@x.de")
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.DRAFT)
        self.event.refresh_from_db()
        mail.outbox.clear()
        self.patch(location_text="Raum 5")
        self.assertEqual(mail.outbox, [])
        self.assertFalse(TimelineEntry.objects.filter(kind=Kind.EVENT_CHANGED).exists())

    def test_paused_event_change_mails(self):
        self.reg(self.event, "a@x.de")
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.PAUSED)
        self.event.refresh_from_db()
        mail.outbox.clear()
        self.patch(location_text="Raum 5")
        self.assertEqual(len(mail.outbox), 1)

    def test_pending_gets_mail_without_ics(self):
        ev = make_event(require_email_verification=False)
        ev.quotas.all().delete()
        make_quota(ev, acceptance="manual")
        self.reg(ev, "p@x.de")
        mail.outbox.clear()
        self.update(ev, location_text="Raum 5")
        (message,) = mail.outbox
        self.assertFalse(has_ics(message))
        self.assertIn("Raum 5", message.body)
        self.assertIn("/", message.body)

    def test_waitlisted_gets_nothing(self):
        ev = make_event(require_email_verification=False)
        ev.quotas.all().delete()
        make_quota(ev, seats=1)
        self.reg(ev, "a@x.de")
        self.reg(ev, "w@x.de")
        mail.outbox.clear()
        self.update(ev, location_text="Raum 5")
        self.assertEqual([m.to for m in mail.outbox], [["a@x.de"]])

    def test_cancelled_gets_nothing(self):
        r = self.reg(self.event, "a@x.de")
        self.run_commit(services.cancel, r)
        mail.outbox.clear()
        self.patch(location_text="Raum 5")
        self.assertEqual(mail.outbox, [])

    def test_unverified_gets_nothing(self):
        ev = make_event(require_email_verification=True)
        self.reg(ev, "u@x.de")
        mail.outbox.clear()
        self.update(ev, location_text="Raum 5")
        self.assertEqual(mail.outbox, [])

    def test_catch_up_does_not_resend(self):
        self.reg(self.event, "a@x.de")
        mail.outbox.clear()
        self.patch(location_text="Raum 5")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(notify.catch_up(), 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_english_registration_gets_english_mail(self):
        self.reg(self.event, "e@x.de", language="en")
        mail.outbox.clear()
        self.patch(location_text="Room 5")
        (message,) = mail.outbox
        self.assertEqual(message.subject, f"Change: {self.event.title}")
        self.assertIn("place", message.body)
