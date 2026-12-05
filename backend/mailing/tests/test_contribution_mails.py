# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core import mail
from django.test import TestCase, override_settings

from events.testing import make_event
from mailing import notify
from mailing.links import manage_url
from mailing.models import SentMail
from mailing.tests.test_compose import BASE, assert_url_parity, html_of
from registrations.models import Registration, TimelineEntry

Kind = TimelineEntry.Kind
S = Registration.Status


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class ContributionMailBase(TestCase):
    def setUp(self):
        self.event = make_event(require_email_verification=False)
        self.registration = Registration.objects.create(
            event=self.event,
            quota=self.event.quotas.first(),
            email="a@x.de",
            name="Anna",
            language="de",
            status=S.CONFIRMED,
        )

    def entry(self, kind, title="Mein <Vortrag>", **data):
        return TimelineEntry.objects.create(
            registration=self.registration,
            kind=kind,
            data={"item": 1, "title": title, **data},
        )

    def send(self, kind, **kw):
        entry = self.entry(kind, **kw)
        return notify.on_timeline_id(entry.id)


class ContributionMailTests(ContributionMailBase):
    def test_each_kind_names_title_and_links_to_registration(self):
        for kind in (
            Kind.CONTRIBUTION_SUBMITTED,
            Kind.CONTRIBUTION_ACCEPTED,
            Kind.CONTRIBUTION_REJECTED,
        ):
            with self.subTest(kind=kind):
                mail.outbox.clear()
                self.assertIsNotNone(self.send(kind, title="Mein Vortrag"))
                (m,) = mail.outbox
                self.assertIn("„Mein Vortrag“", m.body)
                self.assertIn(manage_url(self.registration), m.body)
                self.assertIn("Meine Anmeldung", m.body)
                self.assertEqual(m.attachments, [])
                self.assertNotIn("Status:", m.body)  # no ticket card
                assert_url_parity(self, m.body, html_of(m))

    def test_subjects(self):
        title = self.event.title
        expected = {
            Kind.CONTRIBUTION_SUBMITTED: f"Beitrag eingegangen: {title}",
            Kind.CONTRIBUTION_ACCEPTED: f"Beitrag angenommen: {title}",
            Kind.CONTRIBUTION_REJECTED: f"Beitrag nicht angenommen: {title}",
        }
        for kind, subject in expected.items():
            with self.subTest(kind=kind):
                mail.outbox.clear()
                self.send(kind)
                self.assertEqual(mail.outbox[0].subject, subject)

    def test_english_subject_and_intro(self):
        self.registration.language = "en"
        self.registration.save()
        self.send(Kind.CONTRIBUTION_ACCEPTED, title="Talk")
        m = mail.outbox[0]
        self.assertEqual(m.subject, f"Contribution accepted: {self.event.title}")
        self.assertIn('your contribution "Talk" has been accepted', m.body)

    def test_note_is_escaped_in_html(self):
        self.send(
            Kind.CONTRIBUTION_REJECTED,
            note="Bitte <b>später</b> erneut\nInfos: https://uni.de/a",
        )
        (m,) = mail.outbox
        html = html_of(m)
        self.assertIn("Hinweis des Teams", html)
        self.assertIn("&lt;b&gt;später&lt;/b&gt;", html)
        self.assertNotIn("<b>später", html)
        self.assertIn('<a href="https://uni.de/a"', html)
        self.assertIn("Bitte <b>später</b> erneut", m.body)
        self.assertIn("Mein &lt;Vortrag&gt;", html)
        assert_url_parity(self, m.body, html)

    def test_participant_title_is_escaped_in_html(self):
        for kind in (
            Kind.CONTRIBUTION_SUBMITTED,
            Kind.CONTRIBUTION_ACCEPTED,
            Kind.CONTRIBUTION_REJECTED,
        ):
            with self.subTest(kind=kind):
                mail.outbox.clear()
                self.send(kind, title="Über <b>fett</b>")
                (m,) = mail.outbox
                html = html_of(m)
                self.assertIn("&lt;b&gt;fett&lt;/b&gt;", html)
                self.assertNotIn("<b>fett", html)
                self.assertIn("Über <b>fett</b>", m.body)

    def test_no_note_section_without_note(self):
        self.send(Kind.CONTRIBUTION_ACCEPTED, note="")
        self.assertNotIn("Hinweis des Teams", mail.outbox[0].body)

    def test_no_mail_when_registration_cancelled_or_rejected(self):
        for status in (S.CANCELLED, S.REJECTED):
            with self.subTest(status=status):
                self.registration.status = status
                self.registration.save()
                for kind in (
                    Kind.CONTRIBUTION_SUBMITTED,
                    Kind.CONTRIBUTION_ACCEPTED,
                    Kind.CONTRIBUTION_REJECTED,
                ):
                    self.assertIsNone(self.send(kind))
        self.assertEqual(mail.outbox, [])
        self.assertEqual(SentMail.objects.count(), 0)

    def test_waitlisted_still_gets_mail(self):
        self.registration.status = S.WAITLISTED
        self.registration.save()
        self.assertIsNotNone(self.send(Kind.CONTRIBUTION_SUBMITTED))

    def test_sent_at_most_once(self):
        entry = self.entry(Kind.CONTRIBUTION_SUBMITTED)
        notify.on_timeline_id(entry.id)
        notify.on_timeline_id(entry.id)
        self.assertEqual(len(mail.outbox), 1)


@override_settings(TICKETBAR_PUBLIC_BASE_URL=BASE)
class ScheduledMailTests(ContributionMailBase):
    DATA = {"date": "2027-10-06", "start": "09:30", "end": "10:15", "room": "Saal A",
            "plenary": False}

    def sched(self, **kw):
        return self.send(Kind.CONTRIBUTION_SCHEDULED, **{**self.DATA, **kw})

    def test_scheduled_mail_text_de_and_en(self):
        self.sched(title="Talk")
        m = mail.outbox[0]
        self.assertEqual(m.subject, f"Beitrag eingeplant: {self.event.title}")
        self.assertIn(
            "Ihr Beitrag „Talk“ ist für 6. Oktober 2027, 09:30–10:15 eingeplant, Saal A.",
            m.body,
        )
        self.assertIn(manage_url(self.registration), m.body)
        assert_url_parity(self, m.body, html_of(m))
        mail.outbox.clear()
        self.registration.language = "en"
        self.registration.save()
        self.sched(title="Talk", room="Hall A")
        m = mail.outbox[0]
        self.assertEqual(m.subject, f"Contribution scheduled: {self.event.title}")
        self.assertIn(
            'your contribution "Talk" is scheduled for Oct. 6, 2027, 09:30–10:15, Hall A.',
            m.body,
        )

    def test_plenary_names_all_participants(self):
        self.sched(room="", plenary=True)
        self.assertIn("für alle Teilnehmenden", mail.outbox[0].body)
        mail.outbox.clear()
        self.registration.language = "en"
        self.registration.save()
        self.sched(room="", plenary=True)
        self.assertIn("for all participants", mail.outbox[0].body)

    def test_no_mail_for_cancelled_registration(self):
        for status in (S.CANCELLED, S.REJECTED):
            self.registration.status = status
            self.registration.save()
            self.assertIsNone(self.sched())
        self.assertEqual(mail.outbox, [])


    def test_empty_room_leaves_out_room_part(self):
        self.sched(title="Talk", room="")
        body = mail.outbox[0].body
        self.assertIn("6. Oktober 2027, 09:30–10:15 eingeplant.", body)
        self.assertNotIn(", .", body)
