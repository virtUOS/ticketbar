# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

import html as html_lib
import re
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import formats, timezone, translation

import mailing
from events.models import InviteCode, Question, TeamInvitation
from events.testing import make_event
from mailing import notify
from mailing.compose import PARTICIPANT_TEMPLATES, calendar_section, format_dates, participant_mail
from mailing.invitations import invitation_url, send_invitation, send_organizer_invitation
from mailing.invite_codes import send_invite_code
from mailing.render import render_html, render_text
from mailing.tests.test_mailing import add_second_day, reg
from program.models import Page
from registrations.inquiries import send_inquiry
from registrations.messages import send_message
from registrations.models import TimelineEntry

Kind = TimelineEntry.Kind
BASE = "https://tickets.example.org"


def urls_in_text(text):
    return {u.rstrip(".,;:)") for u in re.findall(r"https?://[^\s<>\"]+", text)}


def urls_in_html(html):
    return {html_lib.unescape(h) for h in re.findall(r'href="(https?://[^"]*)"', html)}


def assert_url_parity(test, text, html):
    test.assertTrue(urls_in_text(text))
    test.assertEqual(urls_in_text(text), urls_in_html(html))


def html_of(message):
    (part,) = [p for p in message.message().walk() if p.get_content_type() == "text/html"]
    return part.get_payload(decode=True).decode()


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class ComposeTests(TestCase):
    def register(self, ev, email="a@x.de", **kw):
        with self.captureOnCommitCallbacks(execute=True):
            r = reg(ev, email, **kw)
        return r

    def test_confirmed_mentions_participant_pages(self):
        now = timezone.now()
        context = {
            "name": "N", "status_line": "S", "title": "T", "location": "",
            "days": [{"starts_at": now, "ends_at": now, "same_day": True}],
            "manage_url": BASE + "/m", "contact_email": "c@x.de",
            "status": "confirmed", "with_ics": False, "unverified": False,
            "calendar_links": [], "calendar_file_url": BASE + "/c.ics",
            "has_participant_pages": True,
        }
        with translation.override("de"):
            mail_ = participant_mail("confirmed", context)
            text, html = render_text(mail_), render_html(mail_)
        for part in (text, html):
            self.assertIn("Weitere Informationen für Teilnehmende", part)
        context["has_participant_pages"] = False
        with translation.override("de"):
            mail_ = participant_mail("confirmed", context)
            text, html = render_text(mail_), render_html(mail_)
        for part in (text, html):
            self.assertNotIn("Weitere Informationen für Teilnehmende", part)

    def test_confirmed_without_pages_has_no_hint(self):
        ev = make_event(require_email_verification=False)
        Page.objects.create(
            event=ev, slug="hotels", title_de="Hotels",
            visibility=Page.Visibility.PUBLIC, is_published=True,
        )
        Page.objects.create(
            event=ev, slug="draft", title_de="Entwurf",
            visibility=Page.Visibility.REGISTERED, is_published=False,
        )
        self.register(ev)
        (m,) = mail.outbox
        for part in (m.body, html_of(m)):
            self.assertNotIn("Weitere Informationen für Teilnehmende", part)

    def test_sent_confirmation_mentions_published_registered_page(self):
        ev = make_event(require_email_verification=False)
        Page.objects.create(
            event=ev, slug="hotels", title_de="Hotels",
            visibility=Page.Visibility.REGISTERED, is_published=True,
        )
        self.register(ev)
        (m,) = mail.outbox
        for part in (m.body, html_of(m)):
            self.assertIn("Weitere Informationen für Teilnehmende", part)
            self.assertIn("„Meine Anmeldung“", part)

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

    def test_reminder_does_not_mention_participant_pages(self):
        start = timezone.now() + timedelta(days=3)
        ev = make_event(
            require_email_verification=False,
            starts_at=start,
            ends_at=start + timedelta(hours=2),
        )
        Page.objects.create(
            event=ev, slug="hotels", title_de="Hotels",
            visibility=Page.Visibility.REGISTERED, is_published=True,
        )
        r = self.register(ev)
        mail.outbox.clear()
        notify.on_timeline(
            TimelineEntry.objects.create(
                registration=r, kind=Kind.REMINDER, data={"days": 3}
            )
        )
        (m,) = mail.outbox
        for part in (m.body, html_of(m)):
            self.assertNotIn("Weitere Informationen für Teilnehmende", part)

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
        self.register(ev, first_name="<script>")
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("&lt;b&gt;Kurs&lt;/b&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("<b>Kurs</b>", m.body)
        self.assertIn("<script>", m.body)

    def test_render_error_still_sends_text(self):
        ev = make_event(require_email_verification=False)
        with (
            self.assertLogs("mailing.render", "ERROR"),
            mock.patch("mailing.render.render_html", side_effect=RuntimeError),
        ):
            self.register(ev)
        (m,) = mail.outbox
        self.assertEqual(m.alternatives, [])
        self.assertIn("Ihre Anmeldung ist bestätigt", m.body)


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class ComposeAttendanceMessageInquiryTests(TestCase):
    def setUp(self):
        self.event = make_event(require_email_verification=False)
        self.author = get_user_model().objects.create_user(username="org")
        with self.captureOnCommitCallbacks(execute=True):
            self.reg = reg(self.event, "a@x.de")
        mail.outbox.clear()

    def test_attendance_request_buttons_and_calendar(self):
        self.reg.attendance_due_at = timezone.now() + timedelta(days=3)
        self.reg.save()
        notify.on_timeline(
            TimelineEntry.objects.create(
                registration=self.reg, kind=Kind.ATTENDANCE_REQUESTED
            )
        )
        (m,) = mail.outbox
        html = html_of(m)
        self.assertRegex(html, r'<td bgcolor="#ad1034"[^>]*><a href="[^"]*\?attend=1"')
        self.assertIn("?attend=0", html)
        self.assertNotRegex(html, r'<td bgcolor="#ad1034"[^>]*><a href="[^"]*\?attend=0"')
        self.assertIn("✕ Ich kann nicht: ", m.body)
        self.assertIn("In den Kalender eintragen", html)
        self.assertNotIn("Sie hängt auch an dieser Mail.", m.body)
        # The intro names the deadline; the section holds buttons only.
        self.assertNotIn("Ohne Bestätigung", m.body)

    def test_message_team_text_escaped_and_linked(self):
        send_message(
            self.event,
            author=self.author,
            texts={
                "subject_de": "Hinweis",
                "body_de": "Bitte <b>pünktlich</b>\nInfos: https://uni.de/a",
                "subject_en": "",
                "body_en": "",
            },
            audience="statuses",
            statuses=["confirmed"],
        )
        notify.send_messages()
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("Mitteilung des Teams", html)
        self.assertIn("&lt;b&gt;pünktlich&lt;/b&gt;", html)
        self.assertNotIn("<b>pünktlich", html)
        self.assertIn("<br>", html)
        self.assertIn('<a href="https://uni.de/a"', html)
        self.assertIn("Bitte <b>pünktlich</b>\nInfos: https://uni.de/a", m.body)

    def test_message_preheader_is_first_line_truncated(self):
        send_message(
            self.event,
            author=self.author,
            texts={
                "subject_de": "Hinweis",
                "body_de": "\n" + "x" * 150 + "\nzweite Zeile",
                "subject_en": "",
                "body_en": "",
            },
            audience="statuses",
            statuses=["confirmed"],
        )
        notify.send_messages()
        html = html_of(mail.outbox[0])
        self.assertRegex(html, r'color:#f3f4f5;">x{119}…(&zwnj;&nbsp;)+</div>')

    def test_inquiry_buttons_per_option(self):
        q = Question.objects.create(
            event=self.event,
            label_de="Was essen Sie?",
            kind="choice",
            options=["Fleisch", "Vegan"],
            allow_other=True,
            hint_de="<script>alert(1)</script>",
        )
        send_inquiry(
            self.event, q, author=self.author, audience="statuses",
            statuses=["confirmed"],
        )
        notify.send_messages()
        (m,) = mail.outbox
        html = html_of(m).replace("&amp;", "&")
        self.assertIn(f"?q={q.id}&a=0", html)
        self.assertIn(f"?q={q.id}&a=1", html)
        self.assertRegex(html, rf'\?q={q.id}"')
        self.assertNotIn("&a=2", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('bgcolor="#ad1034"', html)  # all answers are side buttons
        self.assertIn("Gespeichert wird erst mit", html)
        self.assertNotIn("Status:", m.body)  # no ticket

    def test_all_participant_templates_compose(self):
        self.assertEqual(len(PARTICIPANT_TEMPLATES), 18)
        now = timezone.now()
        context = {
            "name": "N", "status_line": "S", "title": "T", "location": "",
            "days": [{"starts_at": now, "ends_at": now, "same_day": True}],
            "manage_url": BASE + "/m", "verify_url": BASE + "/v",
            "contact_email": "c@x.de", "changes": ["time"], "status": "confirmed",
            "unverified": False, "with_ics": False, "due_at": now,
            "attend_open": True, "attend_yes_url": BASE + "/y",
            "attend_no_url": BASE + "/n",
            "calendar_links": [{"google": BASE + "/g", "outlook": BASE + "/o"}],
            "calendar_file_url": BASE + "/c.ics", "reminder_days": 2,
            "question_label": "Q", "question_hint": "", "answer_links": [("A", BASE + "/a")],
            "has_messages": True, "message_body": "Hi",
            "contribution_title": "Mein Beitrag", "contribution_note": "Hinweis",
            "contribution_when": "6. Oktober 2027, 09:30–10:15", "contribution_room": "Saal A",
        }
        for template in sorted(PARTICIPANT_TEMPLATES):
            with self.subTest(template=template):
                mail_ = participant_mail(template, context)
                self.assertTrue(render_html(mail_))
                assert_url_parity(self, render_text(mail_), render_html(mail_))

    def test_english_message_and_inquiry_have_english_blocks(self):
        with self.captureOnCommitCallbacks(execute=True):
            reg(self.event, "e@x.de", language="en")
        mail.outbox.clear()
        send_message(
            self.event,
            author=self.author,
            texts={"subject_de": "Hinweis", "body_de": "Text", "subject_en": "Note",
                   "body_en": "Text"},
            audience="statuses",
            statuses=["confirmed"],
        )
        q = Question.objects.create(
            event=self.event, label_de="Frage", label_en="Question", kind="bool"
        )
        send_inquiry(
            self.event, q, author=self.author, audience="statuses",
            statuses=["confirmed"],
        )
        notify.send_messages()
        english = [m for m in mail.outbox if m.to == ["e@x.de"]]
        self.assertEqual(len(english), 2)
        for m in english:
            for part in (m.body, html_of(m)):
                self.assertIn("My registration", part)
                self.assertNotIn("Meine Anmeldung", part)
        self.assertIn("Message from the team", english[0].body + english[1].body)

    def test_calendar_section_variants_by_link_count(self):
        link = {"google": BASE + "/g", "outlook": BASE + "/o"}
        base = {"calendar_file_url": BASE + "/c.ics"}
        self.assertIsNone(calendar_section({**base, "calendar_links": []}, attached=False))
        with translation.override("en"):
            one = calendar_section({**base, "calendar_links": [link]}, attached=False)
            many = calendar_section({**base, "calendar_links": [link, link]}, attached=False)
        self.assertEqual(len(one.buttons), 3)
        self.assertEqual(len(many.buttons), 1)
        self.assertIn("individually", many.text)


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class InvitationMailTests(TestCase):
    def test_team_invitation_html_button(self):
        ev = make_event(title="Sommerfest")
        inviter = get_user_model().objects.create(
            username="mia", first_name="Mia", last_name="Meier", language="de"
        )
        inv = TeamInvitation.objects.create(
            event=ev, email="n@x.de", invited_by=inviter,
            expires_at=timezone.now() + timedelta(days=14),
        )
        send_invitation(inv, inviter)
        (m,) = mail.outbox
        url = invitation_url(inv)
        html = html_of(m)
        self.assertRegex(html, rf'<td bgcolor="#ad1034"[^>]*><a href="{url}"')
        self.assertIn("Einladung annehmen", html)
        assert_url_parity(self, m.body, html)
        self.assertIn(url, m.body)
        self.assertIn("Mia Meier", html)

    def test_organizer_invitation_html_button(self):
        from organizers.models import OrganizerInvitation

        ev = make_event()
        inviter = get_user_model().objects.create(username="mia", language="en")
        inv = OrganizerInvitation.objects.create(
            organizer=ev.organizer, email="n@x.de", role="member",
            invited_by=inviter, expires_at=timezone.now() + timedelta(days=14),
        )
        send_organizer_invitation(inv, inviter)
        (m,) = mail.outbox
        html = html_of(m)
        self.assertRegex(
            html, rf'<td bgcolor="#ad1034"[^>]*><a href="{invitation_url(inv)}"'
        )
        self.assertIn("Accept invitation", html)
        assert_url_parity(self, m.body, html)
        self.assertIn("Open the link and log in", m.body)

    def test_invite_code_card_shows_code(self):
        ev = make_event()
        invite = InviteCode.objects.create(
            quota=ev.quotas.get(), code="ABC123", email="g@x.de",
            kind=InviteCode.Kind.PERSONAL,
        )
        send_invite_code(invite, None)
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("Ihr Einladungscode: ABC123", html)
        self.assertIn("Ihr Einladungscode: ABC123", m.body)
        assert_url_parity(self, m.body, html)
        self.assertRegex(html, r'<td bgcolor="#ad1034"[^>]*><a href="[^"]*code=ABC123')

    def test_invite_code_multi_day_lists_all_days(self):
        ev = make_event()
        add_second_day(ev)
        invite = InviteCode.objects.create(
            quota=ev.quotas.get(), code="ABC123", email="g@x.de",
            kind=InviteCode.Kind.PERSONAL,
        )
        send_invite_code(invite, None)
        (m,) = mail.outbox
        with translation.override("de"):
            lines = format_dates(notify.mail_days(ev))
        self.assertEqual(len(lines), 2)
        for part in (m.body, html_of(m)):
            for line in lines:
                self.assertIn(line, part)

    def test_no_txt_templates_left(self):
        found = list(Path(mailing.__file__).parent.glob("templates/mailing/*.txt"))
        self.assertEqual(found, [])
