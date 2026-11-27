# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils.timezone import now

from events.models import Event, TeamMember
from events.testing import make_event, make_organizer
from mailing import notify
from mailing.models import SentMail
from manage.tests.base import ManageTestCase
from manage.tests.test_registrations import add_registration
from organizers.models import Membership
from registrations.engine.status import CANCELLED, CONFIRMED, PENDING, WAITLISTED
from registrations.models import Message, Registration, TimelineEntry

BASE = "/api/manage/events/"


class MessageApiTests(ManageTestCase):
    def setUp(self):
        self.org = make_organizer(contact_email="hoi@example.org")
        self.event = make_event(self.org, require_email_verification=False)
        self.quota = self.event.quotas.get()
        self.user = self.make_user(
            username="mia", email="mia@example.org", first_name="Mia", last_name="Muster"
        )
        TeamMember.objects.create(event=self.event, user=self.user)
        self.url = f"{BASE}{self.event.pk}/messages/"

    def post(self, body, user=None):
        return self.as_user(user or self.user).post(self.url, body, format="json")

    def get(self, url=None, user=None):
        return self.as_user(user or self.user).get(url or self.url)

    def payload(self, **extra):
        return {
            "subject_de": "Hallo",
            "body_de": "Text",
            "audience": "statuses",
            "statuses": ["confirmed"],
            **extra,
        }

    def test_team_sends_and_lists(self):
        add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, CONFIRMED)
        add_registration(self.event, self.quota, PENDING)
        add_registration(self.event, self.quota, WAITLISTED)
        add_registration(self.event, self.quota, CANCELLED)
        res = self.post(self.payload())
        self.assertEqual(res.status_code, 201, res.content)
        body = res.json()
        self.assertEqual(body["skipped"], 0)
        self.assertEqual(body["message"]["recipient_count"], 2)
        data = self.get().json()
        self.assertEqual(data["counts"], {"confirmed": 2, "pending": 1, "waitlisted": 1})
        self.assertEqual(len(data["messages"]), 1)
        entry = data["messages"][0]
        self.assertEqual(entry["sent_count"], 0)
        self.assertEqual(entry["author_name"], "Mia Muster")
        self.assertEqual(entry["subject_de"], "Hallo")
        self.assertEqual(entry["statuses"], ["confirmed"])
        self.assertEqual(entry["audience"], "statuses")

    def test_member_of_organizer_without_team_gets_404(self):
        other = self.make_user(username="otto")
        Membership.objects.create(organizer=self.org, user=other, role="member")
        add_registration(self.event, self.quota, CONFIRMED)
        self.assertEqual(self.get(user=other).status_code, 404)
        self.assertEqual(self.post(self.payload(), user=other).status_code, 404)
        self.assertFalse(Message.objects.exists())

    def test_partial_english_rejected(self):
        add_registration(self.event, self.quota, CONFIRMED)
        res = self.post(self.payload(subject_en="Hello"))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["fields"], {"body_en": ["required"]})
        res = self.post(self.payload(body_en="Text"))
        self.assertEqual(res.json()["fields"], {"subject_en": ["required"]})
        self.assertFalse(Message.objects.exists())

    def test_german_required(self):
        res = self.post({"audience": "statuses", "statuses": ["confirmed"]})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["fields"]["subject_de"], ["required"])
        self.assertEqual(res.json()["fields"]["body_de"], ["required"])

    def test_subject_with_newline_rejected(self):
        add_registration(self.event, self.quota, CONFIRMED)
        res = self.post(self.payload(subject_de="Hallo\nBcc: x@example.org"))
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["fields"], {"subject_de": ["invalid"]})
        res = self.post(self.payload(subject_en="Hi\rthere", body_en="Text"))
        self.assertEqual(res.json()["fields"], {"subject_en": ["invalid"]})
        self.assertFalse(Message.objects.exists())

    def test_no_recipients_409(self):
        res = self.post(self.payload())
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "no_recipients"})
        self.assertFalse(Message.objects.exists())

    def test_invalid_status_and_audience(self):
        res = self.post(self.payload(statuses=["cancelled"]))
        self.assertEqual(res.json()["fields"], {"statuses": ["invalid"]})
        res = self.post(self.payload(audience="all"))
        self.assertEqual(res.json()["fields"], {"audience": ["invalid"]})
        res = self.post(self.payload(statuses=[]))
        self.assertEqual(res.json()["fields"], {"statuses": ["invalid"]})
        res = self.post(self.payload(audience="selected", ids=[]))
        self.assertEqual(res.json()["fields"], {"ids": ["invalid"]})
        res = self.post(self.payload(audience="selected", ids=["1"]))
        self.assertEqual(res.json()["fields"], {"ids": ["invalid"]})

    def test_selected_reports_skipped(self):
        active = add_registration(self.event, self.quota, CONFIRMED)
        gone = add_registration(self.event, self.quota, CANCELLED)
        res = self.post(self.payload(audience="selected", statuses=None, ids=[active.pk, gone.pk]))
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()["skipped"], 1)
        self.assertEqual(res.json()["message"]["recipient_count"], 1)
        self.assertEqual(res.json()["message"]["audience"], "selected")

    def test_detail_shows_recipients_and_texts(self):
        anna = add_registration(self.event, self.quota, CONFIRMED, name="Anna")
        add_registration(self.event, self.quota, CONFIRMED, name="Berta")
        res = self.post(self.payload(subject_en="Hello", body_en="Body"))
        mid = res.json()["message"]["id"]
        entry = TimelineEntry.objects.get(
            registration=anna, kind=TimelineEntry.Kind.MESSAGE, data__message_id=mid
        )
        SentMail.objects.create(key=f"tl:{entry.pk}", sent_at=now())
        res = self.get(f"{self.url}{mid}/")
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        self.assertEqual(data["subject_en"], "Hello")
        self.assertEqual(data["body_de"], "Text")
        self.assertEqual(data["body_en"], "Body")
        self.assertEqual(data["sent_count"], 1)
        self.assertEqual(
            [(r["name"], r["status"], r["delivery"]) for r in data["recipients"]],
            [("Anna", "confirmed", "mailed"), ("Berta", "confirmed", "pending")],
        )
        self.assertEqual(data["open_count"], 1)
        self.assertEqual(data["recipients"][0]["registration_id"], anna.pk)

    def test_cancelled_recipient_completes_progress(self):
        add_registration(self.event, self.quota, CONFIRMED, name="Anna")
        berta = add_registration(self.event, self.quota, CONFIRMED, name="Berta")
        mid = self.post(self.payload()).json()["message"]["id"]
        self.assertEqual(self.get().json()["messages"][0]["open_count"], 2)
        Registration.objects.filter(pk=berta.pk).update(status=CANCELLED)
        notify.send_messages()
        entry = self.get().json()["messages"][0]
        self.assertEqual((entry["sent_count"], entry["open_count"]), (1, 0))
        data = self.get(f"{self.url}{mid}/").json()
        self.assertEqual(data["open_count"], 0)
        self.assertEqual(
            {r["name"]: r["delivery"] for r in data["recipients"]},
            {"Anna": "mailed", "Berta": "not_sent"},
        )

    def test_list_counts_use_constant_queries(self):
        for i in range(3):
            add_registration(self.event, self.quota, CONFIRMED)
            self.post(self.payload())
        with CaptureQueriesContext(connection) as few:
            self.get()
        for i in range(3):
            self.post(self.payload())
        with CaptureQueriesContext(connection) as many:
            self.get()
        self.assertEqual(len(few), len(many))

    def test_duplicate_statuses_are_stored_once(self):
        add_registration(self.event, self.quota, CONFIRMED)
        res = self.post(self.payload(statuses=["confirmed", "confirmed"]))
        self.assertEqual(res.json()["message"]["statuses"], ["confirmed"])

    def test_detail_of_other_event_404(self):
        other = make_event(self.org)
        TeamMember.objects.create(event=other, user=self.user)
        add_registration(self.event, self.quota, CONFIRMED)
        mid = self.post(self.payload()).json()["message"]["id"]
        self.assertEqual(self.get(f"{BASE}{other.pk}/messages/{mid}/").status_code, 404)

    def test_cancelled_event_409(self):
        add_registration(self.event, self.quota, CONFIRMED)
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.CANCELLED)
        res = self.post(self.payload())
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json(), {"code": "event_cancelled"})

    def test_no_patch_or_delete(self):
        add_registration(self.event, self.quota, CONFIRMED)
        mid = self.post(self.payload()).json()["message"]["id"]
        client = self.as_user(self.user)
        for url in (self.url, f"{self.url}{mid}/"):
            for method in (client.put, client.patch, client.delete):
                self.assertEqual(method(url, {}, format="json").status_code, 405)
