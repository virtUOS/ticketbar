# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date, datetime, time, timedelta
from unittest import mock
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from django.core import mail
from django.test import TestCase
from django.utils import formats, timezone, translation

from events.models import Event
from events.schedule import set_days
from events.testing import make_event
from mailing import notify
from mailing.calendar_links import links_for
from mailing.models import SentMail
from registrations import services
from registrations.models import TimelineEntry

Kind = TimelineEntry.Kind
BERLIN = ZoneInfo("Europe/Berlin")


def has_ics(message):
    return any(p.get_content_type() == "text/calendar" for p in message.message().walk())


class AttendanceMailTests(TestCase):
    def setUp(self):
        start = datetime(2026, 12, 10, 10, 0, tzinfo=BERLIN)
        self.event = make_event(
            require_email_verification=False,
            title="Kunst & Kühe",
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )
        with self.captureOnCommitCallbacks(execute=True):
            self.reg = services.register(
                self.event, email="a@x.de", first_name="Anna", last_name="Test", answers={}, language="de"
            )
        self.event = Event.objects.get(pk=self.event.pk)
        mail.outbox.clear()

    def entry(self, kind, data=None):
        return TimelineEntry.objects.create(
            registration=self.reg, kind=kind, data=data or {}
        )

    def open_deadline(self):
        self.reg.attendance_requested_at = timezone.now()
        self.reg.attendance_due_at = timezone.now() + timedelta(days=3)
        self.reg.save()

    def due_text(self):
        """The deadline as mails show it: German date with time of day."""
        with translation.override("de"):
            text = formats.date_format(
                timezone.localtime(self.reg.attendance_due_at), "DATETIME_FORMAT"
            )
        self.assertRegex(text, r"\d{2}:\d{2}")
        return text

    def test_links_single_day(self):
        (link,) = links_for(self.reg)
        self.assertIsNone(link["day"])
        google = urlsplit(link["google"])
        self.assertEqual(google.netloc, "calendar.google.com")
        q = parse_qs(google.query)
        self.assertEqual(q["dates"], ["20261210T090000Z/20261210T110000Z"])
        self.assertEqual(q["text"], ["Kunst & Kühe"])
        self.assertIn("Kunst%20%26%20K%C3%BChe", link["google"])
        outlook = urlsplit(link["outlook"])
        self.assertEqual(outlook.netloc, "outlook.office.com")
        q = parse_qs(outlook.query)
        self.assertEqual(q["startdt"], ["20261210T090000Z"])
        self.assertEqual(q["enddt"], ["20261210T110000Z"])
        self.assertEqual(q["path"], ["/calendar/action/compose"])
        self.assertIn("path=%2Fcalendar%2Faction%2Fcompose", link["outlook"])
        self.assertIn(self.reg.token, q["body"][0])

    def test_links_two_days(self):
        from django.db import transaction

        with transaction.atomic():
            set_days(
                self.event,
                [
                    {"date": date(2026, 12, 10), "start_time": time(10), "duration_minutes": 120},
                    {"date": date(2026, 12, 11), "start_time": time(9), "duration_minutes": 60},
                ],
            )
        event = Event.objects.get(pk=self.event.pk)
        self.reg.event = event
        links = links_for(self.reg)
        self.assertEqual([x["day"] for x in links], [1, 2])
        self.assertIn("20261211T080000Z/20261211T090000Z", links[1]["google"])

    def test_reminder_mail(self):
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 3, 9, 0, tzinfo=BERLIN),
        ):
            row = notify.on_timeline(self.entry(Kind.REMINDER, {"days": 7}))
        self.assertIsNotNone(row)
        (m,) = mail.outbox
        self.assertEqual(m.subject, "Erinnerung: Kunst & Kühe")
        self.assertEqual(m.attachments, [])
        self.assertIn("in 7 Tagen", m.body)
        self.assertIn("calendar.google.com", m.body)
        self.assertIn("calendar.ics", m.body)
        self.assertIn("Sie können nicht kommen?", m.body)
        self.assertIn(f"/r/{self.reg.token}", m.body)

    def test_reminder_states_actual_distance(self):
        # configured 7 days, but the tick was down: sent 2 days before
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 8, 9, 0, tzinfo=BERLIN),
        ):
            notify.on_timeline(self.entry(Kind.REMINDER, {"days": 7}))
        (m,) = mail.outbox
        self.assertIn("in 2 Tagen", m.body)
        self.assertNotIn("7 Tagen", m.body)

    def test_reminder_on_the_day_says_today(self):
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 10, 8, 0, tzinfo=BERLIN),
        ):
            notify.on_timeline(self.entry(Kind.REMINDER, {"days": 1}))
        (m,) = mail.outbox
        self.assertIn("findet heute statt", m.body)
        self.assertNotIn("in 0 Tag", m.body)

    def test_reminder_after_start_sends_nothing(self):
        with mock.patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 12, 10, 10, 0, tzinfo=BERLIN),
        ):
            self.assertIsNone(notify.on_timeline(self.entry(Kind.REMINDER, {"days": 1})))
        self.assertEqual(mail.outbox, [])

    def test_reminder_multi_day_has_no_google_link(self):
        from django.db import transaction

        with transaction.atomic():
            set_days(
                self.event,
                [
                    {"date": date(2026, 12, 10), "start_time": time(10), "duration_minutes": 120},
                    {"date": date(2026, 12, 11), "start_time": time(9), "duration_minutes": 60},
                ],
            )
        notify.on_timeline(self.entry(Kind.REMINDER, {"days": 1}))
        (m,) = mail.outbox
        self.assertNotIn("calendar.google.com", m.body)
        self.assertIn("calendar.ics", m.body)
        self.assertIn("jeden Tag einzeln", m.body)

    def test_reminder_for_cancelled_registration_sends_nothing(self):
        self.reg.status = "cancelled"
        self.reg.save()
        before = SentMail.objects.count()
        self.assertIsNone(notify.on_timeline(self.entry(Kind.REMINDER, {"days": 1})))
        self.assertEqual(SentMail.objects.count(), before)
        self.assertEqual(mail.outbox, [])

    def test_request_mail(self):
        self.open_deadline()
        notify.on_timeline(self.entry(Kind.ATTENDANCE_REQUESTED))
        (m,) = mail.outbox
        self.assertEqual(m.subject, "Kommen Sie noch? Kunst & Kühe")
        self.assertIn("?attend=1", m.body)
        self.assertIn("?attend=0", m.body)
        self.assertEqual(m.attachments, [])
        self.assertIn("Zusage ausstehend bis", m.body)
        self.assertIn(f"bis {self.due_text()} ", m.body)

    def test_nudge_subject(self):
        self.open_deadline()
        notify.on_timeline(self.entry(Kind.ATTENDANCE_NUDGED))
        (m,) = mail.outbox
        self.assertEqual(m.subject, "Bitte Teilnahme zusagen: Kunst & Kühe")
        self.assertEqual(m.attachments, [])
        self.assertIn(f"bis {self.due_text()} ", m.body)

    def test_request_after_confirmation_sends_nothing(self):
        self.open_deadline()
        self.reg.attendance_confirmed_at = timezone.now()
        self.reg.save()
        self.assertIsNone(notify.on_timeline(self.entry(Kind.ATTENDANCE_REQUESTED)))
        self.assertEqual(mail.outbox, [])

    def test_request_after_deadline_sends_nothing(self):
        self.open_deadline()
        self.reg.attendance_due_at = timezone.now() - timedelta(hours=1)
        self.reg.save()
        self.assertIsNone(notify.on_timeline(self.entry(Kind.ATTENDANCE_NUDGED)))

    def test_release_mail_once_without_ics(self):
        self.open_deadline()
        self.reg.status = "cancelled"
        self.reg.save()
        entry = self.entry(Kind.ATTENDANCE_RELEASED, {"from": "confirmed"})
        notify.on_timeline(entry)
        notify.on_timeline(entry)
        (m,) = mail.outbox
        self.assertEqual(m.subject, "Platz freigegeben: Kunst & Kühe")
        self.assertIn("Ihr Platz wurde freigegeben, weil bis", m.body)
        self.assertIn("keine Zusage kam.", m.body)
        self.assertIn(f"bis {self.due_text()} ", m.body)
        self.assertFalse(has_ics(m))

    def test_confirmation_with_open_deadline_has_hint_and_ics(self):
        self.open_deadline()
        notify.on_timeline(self.entry(Kind.STATUS_CHANGED, {"to": "confirmed"}))
        (m,) = mail.outbox
        self.assertEqual(m.subject, "Anmeldung bestätigt: Kunst & Kühe")
        self.assertIn("Bitte sagen Sie bis", m.body)
        self.assertIn(f"bis {self.due_text()} ", m.body)
        self.assertIn("?attend=1", m.body)
        self.assertIn("Ich kann nicht:", m.body)
        self.assertIn("calendar.google.com", m.body)
        self.assertTrue(has_ics(m))

    def test_confirmation_without_deadline_has_no_hint(self):
        notify.on_timeline(self.entry(Kind.STATUS_CHANGED, {"to": "confirmed"}))
        (m,) = mail.outbox
        self.assertNotIn("Bitte sagen Sie bis", m.body)
        self.assertNotIn("?attend=", m.body)

    def test_status_line_suffixes(self):
        from django.utils import translation

        with translation.override("de"):
            self.assertEqual(notify.status_line(self.reg), "Bestätigt")
            self.open_deadline()
            self.assertIn(" – Zusage ausstehend bis ", notify.status_line(self.reg))
            self.assertTrue(notify.status_line(self.reg).endswith(self.due_text()))
            self.reg.attendance_confirmed_at = timezone.now()
            self.assertEqual(
                notify.status_line(self.reg), "Bestätigt – Teilnahme zugesagt"
            )

    def test_online_url_only_for_confirmed_verified(self):
        Event.objects.filter(pk=self.event.pk).update(online_url="https://meet.example/x")
        self.reg.event = Event.objects.get(pk=self.event.pk)
        (link,) = links_for(self.reg)
        self.assertEqual(parse_qs(urlsplit(link["google"]).query)["location"], ["https://meet.example/x"])
        self.assertEqual(parse_qs(urlsplit(link["outlook"]).query)["location"], ["https://meet.example/x"])
        self.reg.event.location_text = "Aula"
        (link,) = links_for(self.reg)
        q = parse_qs(urlsplit(link["google"]).query)
        self.assertEqual(q["location"], ["Aula"])
        self.assertTrue(q["details"][0].endswith("\nhttps://meet.example/x"))
        self.reg.status = "waitlisted"
        (link,) = links_for(self.reg)
        self.assertNotIn("meet.example", link["google"] + link["outlook"])
        self.reg.status = "confirmed"
        self.reg.event.require_email_verification = True
        self.reg.email_verified_at = None
        (link,) = links_for(self.reg)
        self.assertNotIn("meet.example", link["google"] + link["outlook"])
