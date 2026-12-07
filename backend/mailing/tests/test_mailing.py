# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import icalendar
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import translation
from django.utils.formats import date_format
from django.utils.timezone import now

from events.models import Event, EventDay, InviteCode
from events.schedule import day_bounds
from events.testing import make_event, make_organizer, make_quota
from mailing import notify
from mailing.invite_codes import send_invite_code
from mailing.models import SentMail
from mailing.send import retry_pending, send_once
from mailing.tests.backends import FailOnceBackend
from registrations import services
from registrations.engine.status import CONFIRMED, PENDING, WAITLISTED
from registrations.models import TimelineEntry
from venues.models import Venue

BASE = "https://tickets.example.org"
BERLIN = ZoneInfo("Europe/Berlin")


def reg(ev, email, **kw):
    kw.setdefault("answers", {})
    kw.setdefault("language", "de")
    kw.setdefault("first_name", email.split("@")[0])
    kw.setdefault("last_name", "Test")
    return services.register(ev, email=email, **kw)


def ics_part(message):
    (part,) = [
        p for p in message.message().walk() if p.get_content_type() == "text/calendar"
    ]
    return part


def ics_of(message):
    part = ics_part(message)
    cal = icalendar.Calendar.from_ical(part.get_payload(decode=True).decode())
    return part.get_filename(), cal, part


def vevent(cal):
    (ev,) = [c for c in cal.walk() if c.name == "VEVENT"]
    return ev


class SendOnceTests(TestCase):
    def test_send_once_is_idempotent(self):
        kw = dict(to="a@x.de", subject="S", body="B", reply_to="team@x.de")
        first = send_once("k1", **kw)
        second = send_once("k1", **kw)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(first.pk, second.pk)
        self.assertIsNotNone(second.sent_at)
        self.assertEqual(mail.outbox[0].reply_to, ["team@x.de"])
        self.assertEqual(mail.outbox[0].to, ["a@x.de"])

    @override_settings(EMAIL_BACKEND="mailing.tests.backends.FailOnceBackend")
    def test_failed_send_is_retried_once_later(self):
        FailOnceBackend.reset()
        with self.assertLogs("mailing.send", "WARNING"):
            sent = send_once(
                "k2", to="a@x.de", subject="S", body="B", reply_to="t@x.de"
            )
        self.assertIsNone(sent.sent_at)
        self.assertEqual(sent.attempts, 1)
        self.assertIn("SMTPException", sent.last_error)
        self.assertEqual(len(mail.outbox), 0)

        self.assertEqual(retry_pending(), 1)
        self.assertEqual(len(mail.outbox), 1)
        sent.refresh_from_db()
        self.assertIsNotNone(sent.sent_at)

        self.assertEqual(retry_pending(), 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_retry_pending_respects_max_attempts(self):
        SentMail.objects.create(
            key="k3", recipient="a@x.de", subject="S", body_text="B", attempts=5
        )
        self.assertEqual(retry_pending(max_attempts=5), 0)
        self.assertEqual(len(mail.outbox), 0)


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class NotifyTests(TestCase):
    def register(self, ev, email, **kw):
        with self.captureOnCommitCallbacks(execute=True):
            return reg(ev, email, **kw)

    def test_register_sends_verify_mail_without_ics(self):
        ev = make_event(require_email_verification=True)
        r = self.register(ev, "a@x.de", first_name="Anna")
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertEqual(m.attachments, [])
        self.assertIn(f"{BASE}/r/{r.token}?verify=1", m.body)
        self.assertIn("Anna", m.body)
        self.assertIn("Mail unbestätigt", m.body)
        self.assertEqual(m.reply_to, [ev.effective_contact_email()])
        self.assertIn(ev.effective_contact_email(), m.body)
        self.assertEqual(m.to, ["a@x.de"])
        entry = r.timeline.get(kind=TimelineEntry.Kind.REGISTERED)
        self.assertTrue(SentMail.objects.filter(key=f"tl:{entry.id}").exists())

    def test_confirmed_mail_has_ics_with_uid_and_sequence(self):
        organizer = make_organizer()
        venue = Venue.objects.create(
            organizer=organizer, name="Schloss", room="E01", street="Neuer Graben 29",
            postal_code="49074", city="Osnabrück",
        )
        ev = make_event(organizer, require_email_verification=False, venue=venue)
        r = self.register(ev, "a@x.de")
        self.assertEqual(r.status, CONFIRMED)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertIn("Bestätigt", m.body)
        self.assertIn(f"{BASE}/r/{r.token}", m.body)
        filename, cal, part = ics_of(m)
        self.assertEqual(filename, "event.ics")
        self.assertEqual(part.get_param("method"), "PUBLISH")
        self.assertEqual(part.get_content_charset(), "utf-8")
        self.assertEqual(part["Content-Type"].lower().count("charset"), 1)
        self.assertEqual(str(cal["METHOD"]), "PUBLISH")
        e = vevent(cal)
        self.assertEqual(str(e["UID"]), f"{ev.uuid}@tickets.example.org")
        self.assertEqual(int(e["SEQUENCE"]), 0)
        self.assertEqual(str(e["LOCATION"]), ev.location_line())
        self.assertEqual(str(e["SUMMARY"]), ev.title)
        self.assertEqual(str(e["URL"]), f"{BASE}/r/{r.token}")
        self.assertIn(f"{BASE}/r/{r.token}", str(e["DESCRIPTION"]))
        self.assertEqual(e.decoded("DTSTART"), ev.starts_at.replace(microsecond=0))
        self.assertEqual(e.decoded("DTSTART").utcoffset(), timedelta(0))
        self.assertEqual(e.decoded("DTEND"), ev.ends_at.replace(microsecond=0))
        self.assertNotIn("STATUS", e)

    def test_mail_language_follows_registration(self):
        ev = make_event(require_email_verification=False)
        self.register(ev, "en@x.de", language="en")
        self.register(ev, "de@x.de", language="de")
        en, de = mail.outbox
        self.assertIn("Registration confirmed", en.subject)
        self.assertIn("Confirmed", en.body)
        self.assertIn("Anmeldung bestätigt", de.subject)

    def test_mail_is_sent_only_after_commit(self):
        ev = make_event(require_email_verification=False)
        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            try:
                with transaction.atomic():
                    reg(ev, "a@x.de")
                    raise RuntimeError("boom")
            except RuntimeError:
                pass
        self.assertEqual(callbacks, [])
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(SentMail.objects.exists())

    def test_event_cancelled_ics_has_status_cancelled(self):
        ev = make_event(require_email_verification=False)
        self.register(ev, "a@x.de")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel_event(ev, actor=None)
        self.assertEqual(len(mail.outbox), 1)
        m = mail.outbox[0]
        self.assertIn("Abgesagt", m.body)
        _, cal, _ = ics_of(m)
        e = vevent(cal)
        self.assertEqual(str(e["STATUS"]), "CANCELLED")
        ev.refresh_from_db()
        self.assertEqual(int(e["SEQUENCE"]), ev.ics_sequence + 1)
        self.assertEqual(ev.ics_sequence, 0)  # the bump is not persisted

    def test_pending_mail(self):
        ev = make_event(require_email_verification=False)
        q = ev.quotas.get()
        q.acceptance = q.Acceptance.REVIEW
        q.save()
        r = self.register(ev, "a@x.de")
        self.assertEqual(r.status, PENDING)
        m = mail.outbox[0]
        self.assertIn("Vorläufig – wird vom Team geprüft", m.body)
        self.assertEqual(m.attachments, [])
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.decide_pending(r, accept=False, actor=None)
        (m,) = mail.outbox
        self.assertIn("Abgelehnt", m.body)
        self.assertEqual(m.attachments, [])

    def test_waitlist_position_and_promotion_mails(self):
        ev = make_event(require_email_verification=False)
        q = ev.quotas.get()
        q.seats = 1
        q.save()
        a = self.register(ev, "a@x.de")
        self.register(ev, "b@x.de")
        self.register(ev, "c@x.de", language="en")
        self.assertIn("Nachrückerliste (Platz 1)", mail.outbox[1].body)
        self.assertIn("Waiting list (position 2)", mail.outbox[2].body)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel(a)
        self.assertEqual(len(mail.outbox), 2)
        cancelled, promoted = mail.outbox
        self.assertEqual(cancelled.to, ["a@x.de"])
        self.assertIn("Abgesagt", cancelled.body)
        self.assertEqual(cancelled.attachments, [])
        self.assertEqual(promoted.to, ["b@x.de"])
        self.assertIn("Bestätigt", promoted.body)
        self.assertEqual(len(promoted.attachments), 1)

    def test_verify_with_promotion_sends_one_confirmed_mail(self):
        ev = make_event(require_email_verification=True)
        q = ev.quotas.get()
        q.seats = 1
        q.save()
        a = self.register(ev, "a@x.de")
        r = self.register(ev, "b@x.de")
        self.assertEqual(r.status, WAITLISTED)
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel(a)  # b is unverified, so no promotion yet
        r.refresh_from_db()
        self.assertEqual(r.status, WAITLISTED)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            r = services.verify(r)
        self.assertEqual(r.status, CONFIRMED)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Bestätigt", mail.outbox[0].body)
        self.assertEqual(len(mail.outbox[0].attachments), 1)

    def test_verify_without_status_change_sends_status_mail(self):
        ev = make_event(require_email_verification=True)
        q = ev.quotas.get()
        q.acceptance = q.Acceptance.REVIEW
        q.save()
        r = self.register(ev, "a@x.de")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.verify(r)
        (m,) = mail.outbox
        self.assertIn("Vorläufig", m.body)

    def test_expired_and_note_send_no_mail(self):
        ev = make_event(require_email_verification=True)
        t0 = now()
        self.register(ev, "a@x.de", now=t0)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.expire_unverified(now=t0 + timedelta(hours=25))
        self.assertEqual(len(mail.outbox), 0)

    def test_special_characters_are_not_html_escaped(self):
        ev = make_event(require_email_verification=False, title="Kunst & Kultur")
        self.register(ev, "a@x.de", first_name="O'Brien")
        m = mail.outbox[0]
        self.assertIn("O'Brien", m.body)
        self.assertIn("Kunst & Kultur", m.body)
        self.assertIn("Kunst & Kultur", m.subject)

    def test_team_cancel_sends_neutral_cancelled_mail(self):
        ev = make_event(require_email_verification=False)
        r = self.register(ev, "a@x.de")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel(r, by_participant=False, actor=None)
        (m,) = mail.outbox
        self.assertIn("Anmeldung abgesagt", m.subject)
        self.assertIn("Ihre Anmeldung wurde abgesagt.", m.body)
        self.assertNotIn("gewünscht", m.body)
        self.assertIn("Abgesagt", m.body)
        self.assertEqual(m.attachments, [])

    def test_multi_day_event_shows_end_date(self):
        start = datetime(2027, 3, 1, 9, 0, tzinfo=BERLIN)
        multi = make_event(
            require_email_verification=False,
            starts_at=start, ends_at=start + timedelta(days=1, hours=8),
        )
        single = make_event(
            require_email_verification=False,
            starts_at=start, ends_at=start + timedelta(hours=8),
        )
        self.register(multi, "a@x.de")
        self.register(single, "b@x.de")
        multi_mail, single_mail = mail.outbox
        self.assertIn("Wann: 1. März 2027 09:00 – 2. März 2027 17:00", multi_mail.body)
        self.assertIn("Wann: 1. März 2027 09:00 – 17:00", single_mail.body)

    def test_event_cancelled_ics_only_for_previously_confirmed(self):
        ev = make_event(require_email_verification=False)
        q = ev.quotas.get()
        q.seats = 1
        q.save()
        self.register(ev, "a@x.de")
        w = self.register(ev, "w@x.de")
        self.assertEqual(w.status, WAITLISTED)
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel_event(ev, actor=None)
        by_to = {m.to[0]: m for m in mail.outbox}
        self.assertEqual(len(by_to["a@x.de"].attachments), 1)
        self.assertEqual(by_to["w@x.de"].attachments, [])
        self.assertIn("Abgesagt", by_to["w@x.de"].body)

    def test_sent_mail_is_deleted_with_registration(self):
        ev = make_event(require_email_verification=False)
        r = self.register(ev, "a@x.de")
        other = self.register(ev, "b@x.de")
        row = SentMail.objects.get(recipient="a@x.de")
        self.assertEqual(row.registration, r)
        r.delete()
        self.assertFalse(SentMail.objects.filter(recipient="a@x.de").exists())
        self.assertEqual(
            list(SentMail.objects.values_list("registration", flat=True)), [other.pk]
        )


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class CatchUpTests(TestCase):
    def test_catch_up_sends_mail_whose_hook_was_skipped(self):
        ev = make_event(require_email_verification=False)
        reg(ev, "a@x.de")  # on_commit hooks never run in TestCase without capture
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(notify.catch_up(), 1)
        (m,) = mail.outbox
        self.assertEqual(m.to, ["a@x.de"])
        self.assertIn("Bestätigt", m.body)
        self.assertEqual(notify.catch_up(), 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_catch_up_ignores_entries_already_mailed_or_too_old(self):
        ev = make_event(require_email_verification=False)
        with self.captureOnCommitCallbacks(execute=True):
            reg(ev, "a@x.de")
        reg(ev, "old@x.de", now=now() - timedelta(days=4))
        mail.outbox.clear()
        self.assertEqual(notify.catch_up(days=3), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_catch_up_sends_nothing_for_expired_registration(self):
        ev = make_event(require_email_verification=True)
        t0 = now() - timedelta(hours=25)
        r = reg(ev, "a@x.de", now=t0)  # verify mail hook skipped as well
        services.expire_unverified()
        self.assertEqual(
            list(r.timeline.values_list("kind", flat=True)), ["registered", "expired"]
        )
        self.assertEqual(notify.catch_up(), 0)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(SentMail.objects.exists())


def add_second_day(ev):
    """A second day (the next one, same time) for the event made by make_event."""
    first = ev.days.get()
    EventDay.objects.create(
        event=ev,
        date=first.date + timedelta(days=1),
        start_time=first.start_time,
        duration_minutes=first.duration_minutes,
    )


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class MultiDayTests(TestCase):
    def register(self, ev, email):
        with self.captureOnCommitCallbacks(execute=True):
            return reg(ev, email)

    def vevents(self, message):
        _, cal, _ = ics_of(message)
        return [c for c in cal.walk() if c.name == "VEVENT"]

    def test_ics_one_vevent_per_day(self):
        venue = Venue.objects.create(
            organizer=make_organizer(), name="Schloss", room="E01", street="Neuer Graben 29",
            postal_code="49074", city="Osnabrück",
        )
        ev = make_event(
            venue=venue, location_text="Hinterhof", require_email_verification=False
        )
        add_second_day(ev)
        self.register(ev, "a@x.de")
        events = self.vevents(mail.outbox[0])
        self.assertEqual(
            [str(e["UID"]) for e in events],
            [f"{ev.uuid}@tickets.example.org", f"{ev.uuid}-2@tickets.example.org"],
        )
        self.assertEqual({int(e["SEQUENCE"]) for e in events}, {ev.ics_sequence})
        first, second = ev.days.all()
        self.assertEqual(events[0].decoded("DTSTART").date(), first.date)
        self.assertEqual(events[1].decoded("DTSTART").date(), second.date)
        for e in events:
            self.assertIn("Schloss", str(e["LOCATION"]))
            self.assertIn("Hinterhof", str(e["LOCATION"]))

    def test_ics_single_day_keeps_uid(self):
        ev = make_event(require_email_verification=False)
        self.register(ev, "a@x.de")
        (e,) = self.vevents(mail.outbox[0])
        self.assertEqual(str(e["UID"]), f"{ev.uuid}@tickets.example.org")

    def test_ics_cancelled_all_days(self):
        ev = make_event(require_email_verification=False)
        add_second_day(ev)
        self.register(ev, "a@x.de")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel_event(ev, actor=None)
        events = self.vevents(mail.outbox[0])
        self.assertEqual(len(events), 2)
        for e in events:
            self.assertEqual(str(e["STATUS"]), "CANCELLED")
            self.assertEqual(int(e["SEQUENCE"]), ev.ics_sequence + 1)

    def test_ics_removed_day_is_cancelled(self):
        ev = make_event(require_email_verification=False)
        add_second_day(ev)
        ev.ics_day_count = 3  # a third day existed once
        ev.save()
        self.register(ev, "a@x.de")
        events = self.vevents(mail.outbox[0])
        self.assertEqual(
            [str(e["UID"]) for e in events],
            [f"{ev.uuid}@tickets.example.org", f"{ev.uuid}-2@tickets.example.org",
             f"{ev.uuid}-3@tickets.example.org"],
        )
        self.assertNotIn("STATUS", events[0])
        self.assertNotIn("STATUS", events[1])
        self.assertEqual(str(events[2]["STATUS"]), "CANCELLED")
        self.assertEqual(int(events[2]["SEQUENCE"]), ev.ics_sequence + 1)
        self.assertEqual(str(events[2]["SUMMARY"]), ev.title)

    def test_ics_cancelled_event_covers_all_ever_used_uids(self):
        ev = make_event(require_email_verification=False)
        ev.ics_day_count = 3
        ev.save()
        self.register(ev, "a@x.de")
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel_event(ev, actor=None)
        events = self.vevents(mail.outbox[0])
        self.assertEqual(len(events), 3)
        self.assertTrue(all(str(e["STATUS"]) == "CANCELLED" for e in events))

    def test_ics_copied_event_cancels_removed_day(self):
        from datetime import date, time

        from accounts.testing import make_user
        from events.schedule import set_days

        src = make_event(require_email_verification=False)
        days = [
            {"date": date(2030, 6, 3 + i), "start_time": time(9, 0), "duration_minutes": 60}
            for i in range(3)
        ]
        with transaction.atomic():
            set_days(src, days)
        actor = make_user()
        copy = services.copy_event(src, actor=actor)
        self.assertEqual(copy.ics_day_count, 0)  # bulk-created days
        with transaction.atomic():
            copy = type(copy).objects.select_for_update().get(pk=copy.pk)
            set_days(copy, days[:2])
        self.assertEqual(copy.ics_day_count, 3)
        copy.status = copy.Status.PUBLISHED
        copy.save()
        self.register(copy, "a@x.de")
        events = self.vevents(mail.outbox[0])
        self.assertEqual(len(events), 3)
        self.assertEqual(str(events[2]["UID"]), f"{copy.uuid}-3@tickets.example.org")
        self.assertEqual(str(events[2]["STATUS"]), "CANCELLED")

    def test_details_lists_days(self):
        # Fixed daytime: the expected same-day format must not depend on the clock.
        start = datetime(2030, 6, 3, 10, 0, tzinfo=BERLIN)
        ev = make_event(
            require_email_verification=False, location_text="Raum 1\nHinterhof",
            starts_at=start, ends_at=start + timedelta(hours=3),
        )
        add_second_day(ev)
        self.register(ev, "a@x.de")
        body = mail.outbox[0].body
        self.assertIn("Termine:", body)
        self.assertNotIn("Wann:", body)
        first, second = ev.days.all()
        for day in (first, second):
            start, end = day_bounds(
                {"date": day.date, "start_time": day.start_time,
                 "duration_minutes": day.duration_minutes}
            )
            with translation.override("de"):
                expected = (
                    f"{date_format(start, 'DATETIME_FORMAT')} – "
                    f"{date_format(end, 'TIME_FORMAT')}"
                )
            self.assertIn(expected, body)
        self.assertIn("Raum 1", body)
        self.assertIn("Hinterhof", body)

    def test_invite_code_of_dateless_draft(self):
        ev = Event.objects.create(
            organizer=make_organizer(), slug="ohne-termin", title="Ohne Termin",
            status=Event.Status.DRAFT,
        )
        quota = make_quota(ev)
        invite = InviteCode.objects.create(
            quota=quota, code="ABC123", email="g@x.de", kind=InviteCode.Kind.PERSONAL,
        )
        send_invite_code(invite, None)
        self.assertEqual(len(mail.outbox), 1)
        body = mail.outbox[0].body
        self.assertIn("ABC123", body)
        self.assertNotIn("Wann:", body)
        self.assertNotIn("Termine:", body)

    def test_invite_code_lists_days(self):
        ev = make_event()
        add_second_day(ev)
        invite = InviteCode.objects.create(
            quota=ev.quotas.get(), code="ABC123", email="g@x.de",
            kind=InviteCode.Kind.PERSONAL,
        )
        send_invite_code(invite, None)
        body = mail.outbox[0].body
        self.assertIn("Termine:", body)
        self.assertNotIn("Wann:", body)
