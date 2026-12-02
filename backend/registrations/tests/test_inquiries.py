# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from events.models import Question
from events.testing import make_event
from registrations.inquiries import answered_count, asked_question_ids, send_inquiry
from registrations.models import Inquiry, Registration, TimelineEntry
from registrations.services import RegistrationError

S = Registration.Status
K = TimelineEntry.Kind


def reg(event, email, status=S.CONFIRMED, verified=True, answers=None):
    return Registration.objects.create(
        event=event,
        quota=event.quotas.first(),
        email=email,
        name=email.split("@")[0],
        language="de",
        status=status,
        email_verified_at=timezone.now() if verified else None,
        answers=answers or {},
    )


def make_question(event, in_form=True, **kw):
    defaults = {"label": "Diet?", "kind": "text", "in_form": in_form}
    defaults.update(kw)
    return Question.objects.create(event=event, **defaults)


class SendInquiryTests(TestCase):
    def setUp(self):
        self.event = make_event()
        self.q = make_question(self.event)

    def test_status_audience_reaches_only_matching(self):
        a = reg(self.event, "a@example.org", S.CONFIRMED)
        reg(self.event, "b@example.org", S.WAITLISTED)
        inquiry, skipped = send_inquiry(
            self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
        )
        self.assertEqual(skipped, 0)
        self.assertEqual(inquiry.recipient_count, 1)
        entries = TimelineEntry.objects.filter(kind=K.INQUIRY)
        self.assertEqual([e.registration_id for e in entries], [a.pk])
        self.assertEqual(
            entries[0].data, {"inquiry_id": inquiry.pk, "question_id": self.q.pk}
        )

    def test_answered_are_skipped(self):
        reg(self.event, "a@example.org", answers={str(self.q.pk): "x"})
        b = reg(self.event, "b@example.org")
        inquiry, _ = send_inquiry(
            self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
        )
        self.assertEqual(inquiry.recipient_count, 1)
        self.assertEqual(TimelineEntry.objects.get(kind=K.INQUIRY).registration_id, b.pk)

    def test_cancelled_and_unverified_never_mailed(self):
        reg(self.event, "c@example.org", S.CANCELLED)
        reg(self.event, "u@example.org", S.CONFIRMED, verified=False)
        with self.assertRaises(RegistrationError) as cm:
            send_inquiry(
                self.event,
                self.q,
                author=None,
                audience="statuses",
                statuses=["confirmed", "cancelled"],
            )
        self.assertEqual(cm.exception.code, "no_recipients")
        self.event.require_email_verification = True
        self.event.save()
        with self.assertRaises(RegistrationError):
            send_inquiry(
                self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
            )

    def test_selected_with_foreign_id_counts_skipped(self):
        a = reg(self.event, "a@example.org")
        other = reg(make_event(), "o@example.org")
        inquiry, skipped = send_inquiry(
            self.event, self.q, author=None, audience="selected", ids=[a.pk, other.pk]
        )
        self.assertEqual(skipped, 1)
        self.assertEqual(inquiry.recipient_count, 1)

    def test_all_answered_no_recipients_and_no_inquiry(self):
        reg(self.event, "a@example.org", answers={str(self.q.pk): "x"})
        with self.assertRaises(RegistrationError) as cm:
            send_inquiry(
                self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
            )
        self.assertEqual(cm.exception.code, "no_recipients")
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_after_start_event_started(self):
        reg(self.event, "a@example.org")
        now = self.event.starts_at + timedelta(minutes=1)
        with self.assertRaises(RegistrationError) as cm:
            send_inquiry(
                self.event,
                self.q,
                author=None,
                audience="statuses",
                statuses=["confirmed"],
                now=now,
            )
        self.assertEqual(cm.exception.code, "event_started")
        self.assertEqual(Inquiry.objects.count(), 0)

    def test_foreign_question_value_error(self):
        other_q = make_question(make_event())
        with self.assertRaises(ValueError):
            send_inquiry(
                self.event, other_q, author=None, audience="statuses", statuses=["confirmed"]
            )

    def test_second_send_reaches_only_unanswered(self):
        a = reg(self.event, "a@example.org")
        b = reg(self.event, "b@example.org")
        send_inquiry(
            self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
        )
        a.answers = {str(self.q.pk): "x"}
        a.save()
        second, _ = send_inquiry(
            self.event, self.q, author=None, audience="statuses", statuses=["confirmed"]
        )
        self.assertEqual(second.recipient_count, 1)
        last = TimelineEntry.objects.filter(kind=K.INQUIRY).order_by("-id").first()
        self.assertEqual(last.registration_id, b.pk)


class CountTests(TestCase):
    def setUp(self):
        self.event = make_event()

    def test_visible_question_base_is_all_eligible(self):
        q = make_question(self.event)
        reg(self.event, "a@example.org", answers={str(q.pk): "x"})
        reg(self.event, "b@example.org")
        self.assertEqual(answered_count(q), (1, 2))

    def test_hidden_question_base_is_asked_only(self):
        q = make_question(self.event, in_form=False)
        a = reg(self.event, "a@example.org", answers={str(q.pk): "x"})
        reg(self.event, "b@example.org")
        self.assertEqual(answered_count(q), (0, 0))
        TimelineEntry.objects.create(
            registration=a, kind=K.INQUIRY, data={"inquiry_id": 1, "question_id": q.pk}
        )
        self.assertEqual(answered_count(q), (1, 1))

    def test_asked_question_ids(self):
        q = make_question(self.event)
        a = reg(self.event, "a@example.org")
        TimelineEntry.objects.create(
            registration=a, kind=K.INQUIRY, data={"inquiry_id": 1, "question_id": q.pk}
        )
        self.assertEqual(asked_question_ids(a), {q.pk})

    def test_question_with_inquiry_is_protected(self):
        q = make_question(self.event)
        reg(self.event, "a@example.org")
        send_inquiry(
            self.event, q, author=None, audience="statuses", statuses=["confirmed"]
        )
        with self.assertRaises(ProtectedError):
            q.delete()
