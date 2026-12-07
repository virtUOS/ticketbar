# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.utils.timezone import now

from events.models import Question, TeamMember
from events.testing import make_event, make_organizer
from mailing.models import SentMail
from manage.tests.base import ManageTestCase
from manage.tests.test_registrations import add_registration
from organizers.models import Membership
from registrations.engine.status import CANCELLED, CONFIRMED, PENDING
from registrations.models import Inquiry, TimelineEntry

BASE = "/api/manage/events/"


class InquiryApiTests(ManageTestCase):
    def setUp(self):
        self.org = make_organizer(contact_email="hoi@example.org")
        self.event = make_event(self.org, require_email_verification=False)
        self.quota = self.event.quotas.get()
        self.user = self.make_user(
            username="mia", email="mia@example.org", first_name="Mia", last_name="Muster"
        )
        TeamMember.objects.create(event=self.event, user=self.user)
        self.question = Question.objects.create(
            event=self.event, label_de="Essen?", kind="text", in_form=False
        )
        self.url = f"{BASE}{self.event.pk}/questions/{self.question.pk}/inquiries/"

    def post(self, body, url=None, user=None):
        return self.as_user(user or self.user).post(url or self.url, body, format="json")

    def get(self, url=None, user=None):
        return self.as_user(user or self.user).get(url or self.url)

    def answer(self, registration):
        registration.answers = {str(self.question.pk): "x"}
        registration.save(update_fields=["answers"])

    def test_send_by_status_creates_entries(self):
        add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, PENDING)
        add_registration(self.event, self.quota, CANCELLED)
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 201, res.content)
        body = res.json()
        self.assertEqual(body["skipped"], 0)
        self.assertEqual(body["inquiry"]["recipient_count"], 2)
        self.assertEqual(body["inquiry"]["sent_count"], 0)
        self.assertEqual(body["inquiry"]["author_name"], "Mia Muster")
        self.assertEqual(
            TimelineEntry.objects.filter(kind=TimelineEntry.Kind.INQUIRY).count(), 2
        )

    def test_list_shows_recipient_and_sent_count(self):
        reg = add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, CONFIRMED)
        self.post({"audience": "statuses", "statuses": ["confirmed"]})
        entry = TimelineEntry.objects.get(
            registration=reg, kind=TimelineEntry.Kind.INQUIRY
        )
        SentMail.objects.create(key=f"tl:{entry.pk}", sent_at=now())
        data = self.get().json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["recipient_count"], 2)
        self.assertEqual(data[0]["sent_count"], 1)
        self.assertEqual(data[0]["audience"], "statuses")
        self.assertEqual(data[0]["statuses"], ["confirmed"])
        self.assertEqual(data[0]["author_name"], "Mia Muster")

    def test_foreign_question_404(self):
        other = make_event(self.org)
        foreign = Question.objects.create(event=other, label_de="X", kind="text")
        url = f"{BASE}{self.event.pk}/questions/{foreign.pk}/inquiries/"
        self.assertEqual(self.get(url).status_code, 404)
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]}, url=url)
        self.assertEqual(res.status_code, 404)
        self.assertFalse(Inquiry.objects.exists())

    def test_unmanaged_event_404(self):
        other = self.make_user(username="otto")
        Membership.objects.create(organizer=self.org, user=other, role="member")
        add_registration(self.event, self.quota, CONFIRMED)
        self.assertEqual(self.get(user=other).status_code, 404)
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]}, user=other)
        self.assertEqual(res.status_code, 404)

    def test_locked_event_is_read_only(self):
        add_registration(self.event, self.quota, CONFIRMED)
        self.event.locked_by_admin = True
        self.event.save()
        self.assertEqual(self.get().status_code, 200)
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json(), {"code": "event_locked"})
        self.assertFalse(Inquiry.objects.exists())

    def test_all_answered_409_no_recipients(self):
        self.answer(add_registration(self.event, self.quota, CONFIRMED))
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "no_recipients"})
        self.assertFalse(Inquiry.objects.exists())

    def test_event_started_409(self):
        add_registration(self.event, self.quota, CONFIRMED)
        self.event.starts_at = now() - timedelta(hours=1)
        self.event.ends_at = now() + timedelta(hours=1)
        self.event.save()
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "event_started"})

    def test_dateless_draft_409_no_recipients(self):
        self.event.starts_at = None
        self.event.ends_at = None
        self.event.save()
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "no_recipients"})
        self.assertFalse(Inquiry.objects.exists())

    def test_invalid_input_400(self):
        res = self.post({"audience": "statuses", "statuses": ["cancelled"]})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["fields"], {"statuses": ["invalid"]})
        res = self.post({"audience": "statuses", "statuses": []})
        self.assertEqual(res.json()["fields"], {"statuses": ["invalid"]})
        res = self.post({"audience": "all"})
        self.assertEqual(res.json()["fields"], {"audience": ["invalid"]})
        res = self.post({"audience": "selected", "ids": ["1"]})
        self.assertEqual(res.json()["fields"], {"ids": ["invalid"]})
        self.assertFalse(Inquiry.objects.exists())

    def test_selected_reports_skipped(self):
        active = add_registration(self.event, self.quota, CONFIRMED)
        gone = add_registration(self.event, self.quota, CANCELLED)
        res = self.post({"audience": "selected", "ids": [active.pk, gone.pk]})
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()["skipped"], 1)
        self.assertEqual(res.json()["inquiry"]["recipient_count"], 1)
        self.assertEqual(res.json()["inquiry"]["audience"], "selected")

    def test_question_list_has_answer_counts(self):
        a = add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, CONFIRMED)
        self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.answer(a)
        data = self.get(f"{BASE}{self.event.pk}/questions/").json()
        entry = next(q for q in data if q["id"] == self.question.pk)
        self.assertEqual((entry["answered"], entry["answer_base"]), (1, 2))

    def test_delete_question_with_inquiry_409(self):
        add_registration(self.event, self.quota, CONFIRMED)
        self.post({"audience": "statuses", "statuses": ["confirmed"]})
        res = self.as_user(self.user).delete(
            f"{BASE}{self.event.pk}/questions/{self.question.pk}/"
        )
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "question_has_inquiries"})
        self.assertTrue(Question.objects.filter(pk=self.question.pk).exists())

    def test_bulk_inquiry_counts_skipped(self):
        regs = [add_registration(self.event, self.quota, CONFIRMED) for _ in range(3)]
        self.answer(regs[0])
        res = self.as_user(self.user).post(
            f"{BASE}{self.event.pk}/registrations/bulk/",
            {"action": "inquiry", "question_id": self.question.pk, "ids": [r.pk for r in regs]},
            format="json",
        )
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json(), {"sent": 2, "skipped": 1})
        self.assertEqual(Inquiry.objects.get().audience, "selected")

    def test_bulk_inquiry_bad_question(self):
        reg = add_registration(self.event, self.quota, CONFIRMED)
        other = make_event(self.org)
        foreign = Question.objects.create(event=other, label_de="X", kind="text")
        url = f"{BASE}{self.event.pk}/registrations/bulk/"
        for qid in (None, "x", foreign.pk, 99999):
            res = self.as_user(self.user).post(
                url, {"action": "inquiry", "question_id": qid, "ids": [reg.pk]}, format="json"
            )
            self.assertEqual(res.status_code, 400, (qid, res.content))
            self.assertEqual(res.json()["fields"], {"question_id": ["invalid"]})
        self.assertFalse(Inquiry.objects.exists())

    def test_bulk_inquiry_no_recipients_409(self):
        reg = add_registration(self.event, self.quota, CONFIRMED)
        self.answer(reg)
        res = self.as_user(self.user).post(
            f"{BASE}{self.event.pk}/registrations/bulk/",
            {"action": "inquiry", "question_id": self.question.pk, "ids": [reg.pk]},
            format="json",
        )
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "no_recipients"})
