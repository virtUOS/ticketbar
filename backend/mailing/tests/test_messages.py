# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from events.testing import make_event
from mailing import notify
from registrations import services
from registrations.messages import send_message
from registrations.models import Registration, TimelineEntry

S = Registration.Status
HINT_DE = "Das Team hat Hinweise zu dieser Veranstaltung"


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


class MessageMailTests(TestCase):
    def setUp(self):
        self.event = make_event(require_email_verification=False)
        self.author = get_user_model().objects.create_user(username="org")

    def send(self, **texts):
        base = {"subject_de": "Hallo", "body_de": "Guten Tag zusammen",
                "subject_en": "", "body_en": ""}
        base.update(texts)
        message, _ = send_message(
            self.event,
            author=self.author,
            texts=base,
            audience="statuses",
            statuses=["confirmed", "pending", "waitlisted"],
        )
        return message

    def test_tick_step_sends_message_in_language(self):
        reg(self.event, "de@x.de", "de")
        reg(self.event, "en@x.de", "en")
        self.send(subject_en="Hi", body_en="Hello everyone")
        self.assertEqual(notify.send_messages(), 2)
        by_to = {m.to[0]: m for m in mail.outbox}
        en, de = by_to["en@x.de"], by_to["de@x.de"]
        self.assertEqual(en.subject, f"{self.event.title}: Hi")
        self.assertIn("Hello everyone", en.body)
        self.assertEqual(de.subject, f"{self.event.title}: Hallo")
        self.assertIn("Guten Tag zusammen", de.body)
        self.assertIn("This message comes from the team of the event", en.body)
        self.assertIn("Diese Mitteilung kommt vom Team der Veranstaltung", de.body)
        contact = self.event.effective_contact_email()
        for m in (en, de):
            self.assertEqual(m.reply_to, [contact])
            self.assertEqual(m.attachments, [])

    def test_message_without_english_uses_german(self):
        reg(self.event, "en@x.de", "en")
        self.send()
        notify.send_messages()
        (m,) = mail.outbox
        self.assertEqual(m.subject, f"{self.event.title}: Hallo")
        self.assertIn("Guten Tag zusammen", m.body)

    def test_send_messages_idempotent(self):
        reg(self.event, "a@x.de")
        self.send()
        self.assertEqual(notify.send_messages(), 1)
        self.assertEqual(notify.send_messages(), 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_cancelled_before_tick_gets_no_mail(self):
        a = reg(self.event, "a@x.de")
        reg(self.event, "b@x.de")
        self.send()
        with self.captureOnCommitCallbacks(execute=True):
            services.cancel(a)
        mail.outbox.clear()
        self.assertEqual(notify.send_messages(), 1)
        self.assertEqual([m.to[0] for m in mail.outbox], ["b@x.de"])
        notify.send_messages()  # re-checks the skipped entry without error
        self.assertEqual(len(mail.outbox), 1)

    def test_inactive_entries_do_not_starve_active_ones(self):
        gone = [reg(self.event, f"g{i}@x.de") for i in range(3)]
        self.send()
        for r in gone:
            Registration.objects.filter(pk=r.pk).update(status=S.CANCELLED)
        reg(self.event, "late@x.de")
        self.send(subject_de="Spaeter")  # newer entries, mailed after the old ones
        self.assertEqual(notify.send_messages(limit=2), 1)
        self.assertEqual({m.to[0] for m in mail.outbox}, {"late@x.de"})

    def test_catch_up_skips_messages(self):
        reg(self.event, "a@x.de")
        self.send()
        self.assertEqual(notify.catch_up(), 0)
        self.assertEqual(mail.outbox, [])
        self.assertTrue(TimelineEntry.objects.filter(kind="message").exists())

    def test_long_subject_is_truncated(self):
        self.event.title = "T" * 200
        self.event.save()
        reg(self.event, "a@x.de")
        self.send(subject_de="S" * 200)
        self.assertEqual(notify.send_messages(), 1)
        (m,) = mail.outbox
        self.assertLessEqual(len(m.subject), 300)
        self.assertTrue(m.subject.endswith("…"))

    def test_missing_message_sends_nothing(self):
        reg(self.event, "a@x.de")
        message = self.send()
        message.delete()
        self.assertEqual(notify.send_messages(), 0)
        self.assertEqual(mail.outbox, [])

    def test_confirmation_mentions_messages(self):
        reg(self.event, "old@x.de")
        self.send()
        with self.captureOnCommitCallbacks(execute=True):
            services.register(
                self.event, email="new@x.de", first_name="New", last_name="Test", answers={}, language="de"
            )
        (m,) = [m for m in mail.outbox if m.to == ["new@x.de"]]
        self.assertIn(HINT_DE, m.body)

    def test_confirmation_without_message_has_no_hint(self):
        with self.captureOnCommitCallbacks(execute=True):
            services.register(
                self.event, email="new@x.de", first_name="New", last_name="Test", answers={}, language="de"
            )
        (m,) = [m for m in mail.outbox if m.to == ["new@x.de"]]
        self.assertNotIn(HINT_DE, m.body)
