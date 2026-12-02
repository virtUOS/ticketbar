# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from events.models import Question
from events.testing import make_event
from mailing import notify
from mailing.links import answer_url
from mailing.models import SentMail
from registrations.inquiries import send_inquiry
from registrations.models import Registration, TimelineEntry

S = Registration.Status


def reg(event, email, language="de", status=S.CONFIRMED):
    return Registration.objects.create(
        event=event,
        quota=event.quotas.first(),
        email=email,
        name=email.split("@")[0],
        language=language,
        status=status,
        email_verified_at=timezone.now(),
    )


class InquiryMailTests(TestCase):
    def setUp(self):
        self.event = make_event(require_email_verification=False)
        self.author = get_user_model().objects.create_user(username="org")

    def ask(self, **fields):
        fields.setdefault("label_de", "Was essen Sie?")
        fields.setdefault("label_en", "What do you eat?")
        fields.setdefault("kind", "choice")
        question = Question.objects.create(event=self.event, **fields)
        send_inquiry(
            self.event, question, author=self.author,
            audience="statuses", statuses=["confirmed", "pending", "waitlisted"],
        )
        return question

    def test_choice_mail_has_link_per_option(self):
        r = reg(self.event, "a@x.de")
        q = self.ask(
            options=["Fleisch", "Vegan"], options_en=["Meat", "Vegan"],
            hint_de="Wegen des Caterings",
        )
        self.assertEqual(notify.send_messages(), 1)
        m = mail.outbox[0]
        self.assertEqual(m.subject, f"Eine Frage zu {self.event.title}")
        self.assertIn("Was essen Sie?", m.body)
        self.assertIn("Wegen des Caterings", m.body)
        self.assertIn("Fleisch", m.body)
        self.assertIn(f"?q={q.id}&a=0", m.body)
        self.assertIn(f"?q={q.id}&a=1", m.body)
        self.assertNotIn("Sonstiges", m.body)
        self.assertEqual(m.attachments, [])
        self.assertEqual(answer_url(r, q.id, 1), f"{answer_url(r, q.id)}&a=1")

    def test_english_registration(self):
        reg(self.event, "e@x.de", "en")
        q = self.ask(options=["Fleisch", "Vegan"], options_en=["Meat", "Vegan"])
        notify.send_messages()
        m = mail.outbox[0]
        self.assertEqual(m.subject, f"A question about {self.event.title}")
        self.assertIn("What do you eat?", m.body)
        self.assertIn("Meat", m.body)
        self.assertNotIn("Fleisch", m.body)
        self.assertIn("has a question for you", m.body)
        self.assertIn(f"?q={q.id}&a=0", m.body)

    def test_bool_links(self):
        reg(self.event, "a@x.de")
        q = self.ask(kind="bool")
        notify.send_messages()
        body = mail.outbox[0].body
        self.assertIn("Ja: ", body)
        self.assertIn(f"?q={q.id}&a=1", body)
        self.assertIn(f"?q={q.id}&a=0", body)

    def test_allow_other_link(self):
        reg(self.event, "a@x.de")
        q = self.ask(options=["A", "B"], allow_other=True)
        notify.send_messages()
        body = mail.outbox[0].body
        self.assertIn("Sonstiges", body)
        self.assertRegex(body, rf"\?q={q.id}(?!&)")

    def test_multi_and_text_single_link(self):
        reg(self.event, "a@x.de")
        q = self.ask(kind="multi", options=["A", "B"])
        notify.send_messages()
        body = mail.outbox[0].body
        self.assertIn("Antworten", body)
        self.assertIn(f"?q={q.id}", body)
        self.assertNotIn("a=", body)

    def test_answered_before_send_no_mail(self):
        r = reg(self.event, "a@x.de")
        q = self.ask(kind="text")
        r.answers = {str(q.id): "schon"}
        r.save()
        self.assertEqual(notify.send_messages(), 0)
        self.assertEqual(SentMail.objects.count(), 0)

    def test_cancelled_no_mail(self):
        r = reg(self.event, "a@x.de")
        self.ask(kind="text")
        r.status = S.CANCELLED
        r.save()
        self.assertEqual(notify.send_messages(), 0)
        self.assertEqual(SentMail.objects.count(), 0)

    def test_after_start_no_mail(self):
        reg(self.event, "a@x.de")
        self.ask(kind="text")
        self.event.starts_at = timezone.now() - timedelta(hours=1)
        self.event.save()
        self.assertEqual(notify.send_messages(), 0)
        self.assertEqual(SentMail.objects.count(), 0)

    def test_second_on_timeline_sends_nothing(self):
        reg(self.event, "a@x.de")
        self.ask(kind="text")
        entry = TimelineEntry.objects.get(kind=TimelineEntry.Kind.INQUIRY)
        self.assertIsNotNone(notify.on_timeline(entry))
        notify.on_timeline(entry)
        self.assertEqual(SentMail.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_catch_up_skips_inquiries(self):
        reg(self.event, "a@x.de")
        self.ask(kind="text")
        self.assertEqual(notify.catch_up(), 0)
        self.assertEqual(SentMail.objects.count(), 0)
