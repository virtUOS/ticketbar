# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import TestCase, override_settings
from django.utils import formats, timezone, translation

from events.testing import make_event
from mailing import notify
from mailing.tests.test_mailing import add_second_day, reg
from registrations.models import TimelineEntry

Kind = TimelineEntry.Kind
BASE = "https://tickets.example.org"


def html_of(message):
    (part,) = [p for p in message.message().walk() if p.get_content_type() == "text/html"]
    return part.get_payload(decode=True).decode()


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class ComposeTests(TestCase):
    def register(self, ev, email="a@x.de", **kw):
        with self.captureOnCommitCallbacks(execute=True):
            r = reg(ev, email, **kw)
        return r

    def test_confirmed_mail_has_buttons_in_both_versions(self):
        ev = make_event(require_email_verification=False)
        r = self.register(ev)
        (m,) = mail.outbox
        html = html_of(m)
        for part in (m.body, html):
            self.assertIn(notify.manage_url(r), part.replace("&amp;", "&"))
            self.assertIn("calendar.google.com", part)
            self.assertIn("calendar.ics", part)
        self.assertIn("Meine Anmeldung öffnen", html)
        self.assertIn("In den Kalender eintragen", html)
        self.assertIn("Sie hängt auch an dieser Mail.", m.body)

    def test_confirmed_with_attendance_shows_coming_section(self):
        ev = make_event(require_email_verification=False)
        r = self.register(ev)
        mail.outbox.clear()
        r.attendance_due_at = timezone.now() + timedelta(days=3)
        r.save()
        notify.on_timeline(
            TimelineEntry.objects.create(
                registration=r, kind=Kind.STATUS_CHANGED, data={"to": "confirmed"}
            )
        )
        (m,) = mail.outbox
        with translation.override("de"):
            due = formats.date_format(
                timezone.localtime(r.attendance_due_at), "DATETIME_FORMAT"
            )
        self.assertIn("Kommen Sie?", m.body)
        self.assertIn("✓ Ich komme: ", m.body)
        self.assertIn("?attend=1", m.body)
        self.assertIn(f"bis {due} ", m.body)

    def test_multi_day_calendar_section_only_file(self):
        ev = make_event(require_email_verification=False)
        add_second_day(ev)
        self.register(ev)
        (m,) = mail.outbox
        self.assertNotIn("calendar.google.com", m.body)
        self.assertIn("calendar.ics", m.body)
        self.assertIn("jeden Tag einzeln", m.body)
        self.assertIn("Termine:", m.body)
        first, second = ev.days.all()
        with translation.override("de"):
            for day in (first, second):
                self.assertIn(formats.date_format(day.date, "j. F"), m.body)

    def test_verify_mail_has_primary_confirm_button_and_no_my_registration(self):
        ev = make_event(require_email_verification=True)
        self.register(ev)
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("?verify=1", m.body)
        # The primary button is the cell (background) wrapping the link.
        self.assertRegex(
            html, r'<td bgcolor="#ad1034"[^>]*><a href="[^"]*\?verify=1"'
        )
        self.assertNotIn("Meine Anmeldung öffnen", html)
        self.assertNotIn("Meine Anmeldung öffnen", m.body)

    def test_reminder_has_cant_make_it_section(self):
        start = timezone.now() + timedelta(days=3)
        ev = make_event(
            require_email_verification=False,
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )
        r = self.register(ev)
        mail.outbox.clear()
        notify.on_timeline(
            TimelineEntry.objects.create(
                registration=r, kind=Kind.REMINDER, data={"days": 3}
            )
        )
        (m,) = mail.outbox
        html = html_of(m)
        for part in (m.body, html):
            self.assertIn("Sie können nicht kommen?", part)
            self.assertIn("damit jemand anderes nachrücken kann.", part)
        self.assertIn("Meine Anmeldung öffnen", html)
        self.assertNotIn("Meine Anmeldung\n", m.body)
        self.assertNotIn("Sie hängt auch an dieser Mail.", m.body)

    def test_english_registration_gets_english_blocks(self):
        ev = make_event(require_email_verification=False)
        self.register(ev, language="en")
        (m,) = mail.outbox
        for part in (m.body, html_of(m)):
            self.assertIn("Add to your calendar", part)
            self.assertIn("Open my registration", part)
            self.assertNotIn("Kalender", part)
            self.assertNotIn("Meine Anmeldung", part)

    def test_name_and_title_escaped_in_html(self):
        ev = make_event(require_email_verification=False, title="<b>Kurs</b>")
        self.register(ev, name="<script>")
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("&lt;b&gt;Kurs&lt;/b&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("<b>Kurs</b>", m.body)
        self.assertIn("<script>", m.body)

    def test_render_error_still_sends_text(self):
        ev = make_event(require_email_verification=False)
        with self.assertLogs("mailing.render", "ERROR"):
            with mock.patch("mailing.render.render_html", side_effect=RuntimeError):
                self.register(ev)
        (m,) = mail.outbox
        self.assertEqual(m.alternatives, [])
        self.assertIn("Ihre Anmeldung ist bestätigt", m.body)
