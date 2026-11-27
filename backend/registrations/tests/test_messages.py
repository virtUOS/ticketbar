# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from events.testing import make_event
from registrations.messages import eligible_registrations, visible_messages
from registrations.models import Message, Registration, TimelineEntry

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
