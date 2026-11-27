# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone

from events.testing import make_event
from mailing.models import SentMail
from registrations.messages import (
    eligible_registrations,
    send_message,
    sent_count,
    visible_messages,
)
from registrations.models import Message, Registration, TimelineEntry
from registrations.services import RegistrationError

S = Registration.Status


def reg(event, email, status, verified=True):
    return Registration.objects.create(
        event=event,
        quota=event.quotas.first(),
        email=email,
        name=email.split("@")[0],
        language="de",
        status=status,
        email_verified_at=timezone.now() if verified else None,
    )


def msg(event, audience="statuses", statuses=("confirmed",), subject="S"):
    return Message.objects.create(
        event=event,
        subject_de=subject,
        body_de="B",
        audience=audience,
        statuses=list(statuses),
    )


def deliver(message, registration):
    TimelineEntry.objects.create(
        registration=registration,
        kind=TimelineEntry.Kind.MESSAGE,
        data={"message_id": message.pk},
    )


class TextTests(TestCase):
    def test_text_falls_back_to_german(self):
        m = Message(subject_de="Hallo", body_de="Text")
        self.assertEqual(m.text("en"), ("Hallo", "Text"))
        m.subject_en, m.body_en = "Hi", "Body"
        self.assertEqual(m.text("en"), ("Hi", "Body"))
        self.assertEqual(m.text("de"), ("Hallo", "Text"))


class EligibleTests(TestCase):
    def test_eligible_excludes_cancelled_rejected_unverified(self):
        event = make_event(require_email_verification=True)
        a = reg(event, "a@x.de", S.CONFIRMED)
        b = reg(event, "b@x.de", S.PENDING)
        c = reg(event, "c@x.de", S.WAITLISTED)
        reg(event, "d@x.de", S.CONFIRMED, verified=False)
        reg(event, "e@x.de", S.CANCELLED)
        reg(event, "f@x.de", S.REJECTED)
        self.assertEqual(set(eligible_registrations(event)), {a, b, c})


class VisibleTests(TestCase):
    def setUp(self):
        self.event = make_event()

    def test_visible_status_message_for_latecomer(self):
        m = msg(self.event)
        late = reg(self.event, "a@x.de", S.CONFIRMED)
        waiting = reg(self.event, "b@x.de", S.WAITLISTED)
        self.assertEqual(list(visible_messages(late)), [m])
        self.assertEqual(list(visible_messages(waiting)), [])
        waiting.status = S.CONFIRMED
        waiting.save()
        self.assertEqual(list(visible_messages(waiting)), [m])

    def test_status_message_hidden_from_unverified_registration(self):
        event = make_event(require_email_verification=True)
        m = msg(event)
        unverified = reg(event, "u@x.de", S.CONFIRMED, verified=False)
        verified = reg(event, "v@x.de", S.CONFIRMED)
        self.assertEqual(list(visible_messages(unverified)), [])
        self.assertEqual(list(visible_messages(verified)), [m])

    def test_visible_selected_only_for_recipients(self):
        m = msg(self.event, audience="selected", statuses=())
        a = reg(self.event, "a@x.de", S.CONFIRMED)
        b = reg(self.event, "b@x.de", S.CONFIRMED)
        deliver(m, a)
        self.assertEqual(list(visible_messages(a)), [m])
        self.assertEqual(list(visible_messages(b)), [])

    def test_delivered_message_stays_after_cancel(self):
        delivered = msg(self.event, subject="D")
        general = msg(self.event, subject="G")
        a = reg(self.event, "a@x.de", S.CONFIRMED)
        deliver(delivered, a)
        a.status = S.CANCELLED
        a.save()
        self.assertEqual(list(visible_messages(a)), [delivered])
        self.assertNotIn(general, visible_messages(a))

    def test_visible_newest_first_no_duplicates(self):
        a = reg(self.event, "a@x.de", S.CONFIRMED)
        old = msg(self.event, subject="old")
        deliver(old, a)
        new = msg(self.event, subject="new")
        Message.objects.filter(pk=old.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )
        self.assertEqual(list(visible_messages(a)), [new, old])
        self.assertEqual(visible_messages(a).count(), 2)


TEXTS = {"subject_de": "Hallo", "body_de": "Text", "subject_en": "", "body_en": ""}


class SendTests(TestCase):
    def setUp(self):
        self.event = make_event()
        self.author = get_user_model().objects.create_user(username="org")

    def test_send_to_statuses_creates_entries_no_mail(self):
        reg(self.event, "a@x.de", S.CONFIRMED)
        reg(self.event, "b@x.de", S.CONFIRMED)
        reg(self.event, "c@x.de", S.PENDING)
        reg(self.event, "d@x.de", S.WAITLISTED)
        with self.captureOnCommitCallbacks(execute=True):
            m, skipped = send_message(
                self.event,
                author=self.author,
                texts=TEXTS,
                audience="statuses",
                statuses=["confirmed", "pending"],
            )
        self.assertEqual(skipped, 0)
        self.assertEqual(m.recipient_count, 3)
        entries = TimelineEntry.objects.filter(kind="message")
        self.assertEqual(entries.count(), 3)
        for e in entries:
            self.assertEqual(e.data["message_id"], m.pk)
            self.assertEqual(e.actor, self.author)
        self.assertEqual(len(mail.outbox), 0)

    def test_send_selected_skips_foreign_and_inactive(self):
        a = reg(self.event, "a@x.de", S.CONFIRMED)
        b = reg(self.event, "b@x.de", S.CANCELLED)
        other = make_event()
        c = reg(other, "c@x.de", S.CONFIRMED)
        m, skipped = send_message(
            self.event,
            author=self.author,
            texts=TEXTS,
            audience="selected",
            ids=[a.pk, b.pk, c.pk, 999999, a.pk],
        )
        self.assertEqual(m.recipient_count, 1)
        self.assertEqual(skipped, 3)

    def test_send_no_recipients_saves_nothing(self):
        reg(self.event, "a@x.de", S.CANCELLED)
        with self.assertRaises(RegistrationError) as cm:
            send_message(
                self.event,
                author=self.author,
                texts=TEXTS,
                audience="statuses",
                statuses=["confirmed", "pending", "waitlisted"],
            )
        self.assertEqual(cm.exception.code, "no_recipients")
        self.assertEqual(Message.objects.count(), 0)

    def test_sent_count(self):
        reg(self.event, "a@x.de", S.CONFIRMED)
        reg(self.event, "b@x.de", S.CONFIRMED)
        m, _ = send_message(
            self.event,
            author=self.author,
            texts=TEXTS,
            audience="statuses",
            statuses=["confirmed"],
        )
        self.assertEqual(sent_count(m), 0)
        entry = TimelineEntry.objects.filter(kind="message").first()
        SentMail.objects.create(
            key=f"tl:{entry.pk}",
            recipient="a@x.de",
            subject="s",
            body_text="b",
            sent_at=timezone.now(),
        )
        self.assertEqual(sent_count(m), 1)
