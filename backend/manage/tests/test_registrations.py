# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.core import mail
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.timezone import now

from events.models import Event, Question, Quota, TeamMember
from events.testing import make_event, make_organizer, make_quota
from manage.tests.base import ManageTestCase
from organizers.models import Membership
from registrations.engine.status import (
    CANCELLED,
    CONFIRMED,
    PENDING,
    REJECTED,
    WAITLISTED,
)
from registrations.models import (
    Message,
    Registration,
    TimelineEntry,
    compose_name,
    split_name,
)
from registrations.queries import waitlist_position, waitlist_positions

BASE = "/api/manage/events/"


def add_registration(event, quota, status, *, title="", name=None, email=None, verified=True,
                     companions=0, created_at=None, answers=None):
    n = Registration.objects.count() + 1
    first_name, last_name = split_name(name or f"Person {n}")
    return Registration.objects.create(
        event=event,
        quota=quota,
        title=title,
        first_name=first_name,
        last_name=last_name,
        name=compose_name(title, first_name, last_name),
        email=email or f"p{n}@example.org",
        companions=companions,
        answers=answers or {},
        language="de",
        status=status,
        email_verified_at=now() if verified else None,
        created_at=created_at or now() + timedelta(seconds=n),
    )


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RegistrationSetup(ManageTestCase):
    def setUp(self):
        self.org = make_organizer(contact_email="hoi@example.org")
        self.event = make_event(
            self.org, title="Sommerfest", slug="sommerfest", require_email_verification=False
        )
        self.quota = self.event.quotas.get()
        self.user = self.make_user(
            username="mia", email="mia@example.org", first_name="Mia", last_name="Muster"
        )
        TeamMember.objects.create(event=self.event, user=self.user)
        self.url = f"{BASE}{self.event.pk}/registrations/"

    def get(self, url, user=None, **params):
        return self.as_user(user or self.user).get(url, params)

    def post(self, url, body=None, user=None):
        return self.as_user(user or self.user).post(url, body or {}, format="json")


class ListTests(RegistrationSetup):
    def test_list_filters_and_search(self):
        vip = make_quota(self.event, name="VIP", seats=1)
        anna = add_registration(self.event, self.quota, CONFIRMED, name="Anna Alt")
        ben = add_registration(self.event, vip, PENDING, name="Ben", email="ben@uni.de")
        w1 = add_registration(self.event, vip, WAITLISTED, name="Carla", companions=1)
        w2 = add_registration(self.event, vip, WAITLISTED, name="Dora", verified=False)
        res = self.get(self.url)
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        self.assertEqual(data["count"], 4)
        self.assertEqual([r["id"] for r in data["results"]], [anna.pk, ben.pk, w1.pk, w2.pk])
        first = data["results"][0]
        self.assertEqual(
            first,
            {
                "id": anna.pk,
                "name": "Anna Alt",
                "email": anna.email,
                "status": CONFIRMED,
                "email_unverified": False,
                "quota": {"id": self.quota.pk, "name": "Allgemein"},
                "companions": 0,
                "created_at": first["created_at"],
                "waitlist_position": None,
                "attendance_due_at": None,
                "attendance_confirmed_at": None,
            },
        )
        by_id = {r["id"]: r for r in data["results"]}
        self.assertEqual(by_id[w1.pk]["waitlist_position"], 1)
        self.assertEqual(by_id[w2.pk]["waitlist_position"], 2)
        self.assertFalse(by_id[w2.pk]["email_unverified"])  # no verification required

        ids = lambda res: [r["id"] for r in res.json()["results"]]  # noqa: E731
        self.assertEqual(ids(self.get(self.url, status="waitlisted")), [w1.pk, w2.pk])
        self.assertEqual(ids(self.get(self.url, quota=vip.pk)), [ben.pk, w1.pk, w2.pk])
        self.assertEqual(ids(self.get(self.url, q="UNI.DE")), [ben.pk])
        self.assertEqual(ids(self.get(self.url, q="alt")), [anna.pk])
        self.assertEqual(self.get(self.url, status="nope").status_code, 400)
        self.assertEqual(self.get(self.url, quota="x").status_code, 400)
        paged = self.get(self.url, page_size=2, page=2).json()
        self.assertEqual([r["id"] for r in paged["results"]], [w1.pk, w2.pk])

    def test_unverified_flag_and_positions_match_single_query(self):
        Event.objects.filter(pk=self.event.pk).update(require_email_verification=True)
        regs = [
            add_registration(self.event, self.quota, WAITLISTED, verified=i % 2 == 0)
            for i in range(5)
        ]
        res = self.get(self.url).json()["results"]
        self.assertEqual([r["email_unverified"] for r in res], [False, True, False, True, False])
        for registration in Registration.objects.select_related("event"):
            self.assertEqual(
                waitlist_positions([registration]).get(registration.pk),
                waitlist_position(registration),
            )
        self.assertEqual([r["waitlist_position"] for r in res], [1, None, 2, None, 3])
        self.assertEqual(len(regs), 5)

    def test_list_query_count_is_constant(self):
        for _ in range(3):
            add_registration(self.event, self.quota, WAITLISTED)
        self.as_user(self.user)
        with CaptureQueriesContext(connection) as small:
            self.client.get(self.url)
        for _ in range(10):
            add_registration(self.event, make_quota(self.event), WAITLISTED)
        with CaptureQueriesContext(connection) as large:
            self.client.get(self.url)
        self.assertEqual(len(small), len(large))

    def test_list_404_for_foreign_event(self):
        stranger = self.make_user(username="x")
        self.assertEqual(self.get(self.url, user=stranger).status_code, 404)


    def test_attendance_filter_and_fields(self):
        due = now() + timedelta(days=2)
        open_ = add_registration(self.event, self.quota, CONFIRMED, name="Offen")
        done = add_registration(self.event, self.quota, CONFIRMED, name="Zugesagt")
        plain = add_registration(self.event, self.quota, CONFIRMED, name="Ohne")
        waiting = add_registration(self.event, self.quota, WAITLISTED, name="Warte")
        # confirmed attendance, cancelled later: no longer counts as "confirmed"
        gone = add_registration(self.event, self.quota, CANCELLED, name="Weg")
        Registration.objects.filter(pk__in=[open_.pk, done.pk, waiting.pk]).update(attendance_due_at=due)
        Registration.objects.filter(pk__in=[done.pk, gone.pk]).update(attendance_confirmed_at=now())
        ids = lambda res: [r["id"] for r in res.json()["results"]]  # noqa: E731
        self.assertEqual(ids(self.get(self.url, attendance="open")), [open_.pk])
        self.assertEqual(ids(self.get(self.url, attendance="confirmed")), [done.pk])
        self.assertEqual(len(ids(self.get(self.url, attendance="nope"))), 5)
        by_id = {r["id"]: r for r in self.get(self.url).json()["results"]}
        self.assertIsNotNone(by_id[open_.pk]["attendance_due_at"])
        self.assertIsNone(by_id[open_.pk]["attendance_confirmed_at"])
        self.assertIsNotNone(by_id[done.pk]["attendance_confirmed_at"])
        self.assertIsNone(by_id[plain.pk]["attendance_due_at"])
        detail = self.get(f"{self.url}{done.pk}/").json()
        self.assertIsNotNone(detail["attendance_confirmed_at"])
        self.assertIsNotNone(detail["attendance_due_at"])


class DetailTests(RegistrationSetup):
    def test_detail_contains_timeline_and_notes(self):
        q1 = Question.objects.create(
            event=self.event, label_de="Essen", label_en="Food", kind=Question.Kind.MULTI,
            options=["Veggie", "Fleisch"],
        )
        q2 = Question.objects.create(
            event=self.event, label_de="Bus", label_en="Bus", kind=Question.Kind.BOOL, position=1
        )
        r = add_registration(
            self.event, self.quota, CONFIRMED,
            answers={str(q1.pk): ["Veggie"], "999": "weg"},
        )
        r.companion_names = "Paul"
        r.save()
        TimelineEntry.objects.create(registration=r, kind="registered", data={"status": "confirmed"})
        res = self.post(f"{self.url}{r.pk}/notes/", {"text": "  Rollstuhl  "})
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()["data"], {"text": "Rollstuhl"})
        self.assertEqual(res.json()["actor_name"], "Mia Muster")

        res = self.as_user(self.user).get(f"{self.url}{r.pk}/", HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(res.status_code, 200, res.content)
        data = res.json()
        self.assertEqual(data["companion_names"], "Paul")
        self.assertEqual(data["status"], CONFIRMED)
        self.assertEqual(
            data["answers"],
            [
                {"question_id": q1.pk, "label": "Food", "value": ["Veggie"]},
                {"question_id": q2.pk, "label": "Bus", "value": None},
            ],
        )
        self.assertEqual([t["kind"] for t in data["timeline"]], ["registered", "note"])
        self.assertEqual(data["timeline"][1]["data"], {"text": "Rollstuhl"})
        self.assertEqual(data["timeline"][1]["actor_name"], "Mia Muster")
        self.assertIsNone(data["timeline"][0]["actor_name"])

    def test_detail_timeline_shows_message_subject(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        message = Message.objects.create(
            event=self.event, subject_de="Laptop", subject_en="Laptop EN", body_de="x",
            audience=Message.Audience.SELECTED,
        )
        TimelineEntry.objects.create(registration=r, kind="message", data={"message_id": message.pk})
        TimelineEntry.objects.create(registration=r, kind="message", data={"message_id": 999999})
        message.delete()
        res = self.as_user(self.user).get(f"{self.url}{r.pk}/", HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(res.status_code, 200, res.content)
        entries = res.json()["timeline"]
        self.assertEqual(entries[0]["data"]["subject"], "")
        self.assertEqual(entries[1]["data"]["subject"], "")

    def test_detail_timeline_message_subject_is_german_and_batched(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        ids = []
        for i in range(3):
            m = Message.objects.create(
                event=self.event, subject_de=f"Betreff {i}", subject_en=f"Subject {i}", body_de="x",
                audience=Message.Audience.SELECTED,
            )
            ids.append(m.pk)
            TimelineEntry.objects.create(registration=r, kind="message", data={"message_id": m.pk})
        client = self.as_user(self.user)
        with CaptureQueriesContext(connection) as ctx:
            res = client.get(f"{self.url}{r.pk}/", HTTP_ACCEPT_LANGUAGE="en")
        subjects = [e["data"]["subject"] for e in res.json()["timeline"]]
        self.assertEqual(subjects, ["Betreff 0", "Betreff 1", "Betreff 2"])
        self.assertEqual(
            sum(1 for q in ctx.captured_queries if "registrations_message" in q["sql"]), 1
        )

    def test_detail_of_other_event_is_404(self):
        other = make_event(self.org)
        r = add_registration(other, other.quotas.get(), CONFIRMED)
        self.assertEqual(self.get(f"{self.url}{r.pk}/").status_code, 404)


class ActionTests(RegistrationSetup):
    def test_accept_reject_cancel_go_through_services(self):
        Quota.objects.filter(pk=self.quota.pk).update(acceptance=Quota.Acceptance.REVIEW)
        a = add_registration(self.event, self.quota, PENDING)
        b = add_registration(self.event, self.quota, PENDING)
        c = add_registration(self.event, self.quota, CONFIRMED)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.post(f"{self.url}{a.pk}/accept/")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], CONFIRMED)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(f"{self.url}{b.pk}/reject/").json()["status"], REJECTED)
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.post(f"{self.url}{c.pk}/cancel/").json()["status"], CANCELLED)
        for registration, to in ((a, CONFIRMED), (b, REJECTED), (c, CANCELLED)):
            entry = registration.timeline.get()
            self.assertEqual(entry.kind, "status_changed")
            self.assertEqual(entry.data["to"], to)
            self.assertEqual(entry.actor, self.user)
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), sorted([a.email, b.email, c.email]))
        # Again: the service refuses with a conflict.
        res = self.post(f"{self.url}{a.pk}/accept/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "not_pending"}))
        res = self.post(f"{self.url}{c.pk}/cancel/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "not_cancellable"}))

    def test_confirm_attendance_by_team(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        res = self.post(f"{self.url}{r.pk}/confirm_attendance/")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertIsNotNone(res.json()["attendance_confirmed_at"])
        entry = r.timeline.get(kind="attendance_confirmed")
        self.assertEqual(entry.actor, self.user)
        res = self.post(f"{self.url}{r.pk}/confirm_attendance/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "not_confirmable"}))
        other = self.make_user(username="fremd", email="f@example.org")
        r2 = add_registration(self.event, self.quota, CONFIRMED)
        self.assertEqual(self.post(f"{self.url}{r2.pk}/confirm_attendance/", user=other).status_code, 404)
        res = self.post(f"{self.url}bulk/", {"action": "confirm_attendance", "ids": [r2.pk]})
        self.assertEqual(res.status_code, 400)

    def test_offer_ignores_cutoff_but_not_seats(self):
        Event.objects.filter(pk=self.event.pk).update(promote_until_hours_before=24 * 30)
        Quota.objects.filter(pk=self.quota.pk).update(seats=1)
        add_registration(self.event, self.quota, CONFIRMED)
        w = add_registration(self.event, self.quota, WAITLISTED)
        res = self.post(f"{self.url}{w.pk}/offer/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "no_seat"}))
        Quota.objects.filter(pk=self.quota.pk).update(seats=2)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.post(f"{self.url}{w.pk}/offer/")
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(res.json()["status"], CONFIRMED)
        entry = w.timeline.get()
        self.assertEqual(entry.data, {"from": WAITLISTED, "to": CONFIRMED, "manual": True})
        self.assertEqual(entry.actor, self.user)
        self.assertEqual([m.to for m in mail.outbox], [[w.email]])
        res = self.post(f"{self.url}{w.pk}/offer/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "not_waitlisted"}))

    def test_note_no_mail(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.post(f"{self.url}{r.pk}/notes/", {"text": "Ruft zurück"})
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(mail.outbox, [])
        self.assertEqual(r.timeline.get().kind, "note")
        for body in ({"text": "  "}, {"text": "x" * 2001}, {}, {"text": 3}):
            res = self.post(f"{self.url}{r.pk}/notes/", body)
            self.assertEqual((res.status_code, res.json()), (400, {"code": "invalid_note"}))

    def test_note_allowed_on_cancelled_event(self):
        r = add_registration(self.event, self.quota, CANCELLED)
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.CANCELLED)
        res = self.post(f"{self.url}{r.pk}/notes/", {"text": "Nachgefragt"})
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(r.timeline.get().kind, "note")

    def test_note_blocked_on_locked_event_for_team(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        Event.objects.filter(pk=self.event.pk).update(
            locked_by_admin=True, status=Event.Status.CANCELLED
        )
        res = self.post(f"{self.url}{r.pk}/notes/", {"text": "Nachgefragt"})
        self.assertEqual((res.status_code, res.json()), (403, {"code": "event_locked"}))
        self.assertFalse(r.timeline.exists())

    def test_bulk_mixed_results(self):
        Quota.objects.filter(pk=self.quota.pk).update(acceptance=Quota.Acceptance.REVIEW)
        a = add_registration(self.event, self.quota, PENDING)
        b = add_registration(self.event, self.quota, CONFIRMED)
        other = make_event(self.org)
        foreign = add_registration(other, other.quotas.get(), PENDING)
        with self.captureOnCommitCallbacks(execute=True):
            res = self.post(
                f"{self.url}bulk/", {"action": "accept", "ids": [a.pk, b.pk, foreign.pk, 999999]}
            )
        self.assertEqual(res.status_code, 200, res.content)
        self.assertEqual(
            res.json(),
            {
                "results": {
                    str(a.pk): "ok",
                    str(b.pk): "not_pending",
                    str(foreign.pk): "not_found",
                    "999999": "not_found",
                }
            },
        )
        a.refresh_from_db()
        foreign.refresh_from_db()
        self.assertEqual((a.status, foreign.status), (CONFIRMED, PENDING))
        self.assertEqual([m.to for m in mail.outbox], [[a.email]])
        res = self.post(f"{self.url}bulk/", {"action": "cancel", "ids": [a.pk, b.pk]})
        self.assertEqual(res.json()["results"], {str(a.pk): "ok", str(b.pk): "ok"})

    def test_bulk_validation(self):
        for body in (
            {"action": "offer", "ids": [1]},
            {"action": "accept", "ids": []},
            {"action": "accept", "ids": list(range(1, 502))},
            {"action": "accept", "ids": ["1"]},
            {"action": "accept", "ids": [True]},
            {"action": "accept"},
        ):
            res = self.post(f"{self.url}bulk/", body)
            self.assertEqual(res.status_code, 400, body)
            self.assertEqual(res.json()["code"], "invalid")

    def test_writes_respect_lock_and_cancelled(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        res = self.post(f"{self.url}{r.pk}/notes/", {"text": "x"})
        self.assertEqual((res.status_code, res.json()), (403, {"code": "event_locked"}))
        self.assertEqual(self.post(f"{self.url}bulk/", {"action": "cancel", "ids": [r.pk]})
                         .status_code, 403)
        self.assertEqual(self.get(self.url).status_code, 200)
        admin = self.make_user(username="admin")
        Membership.objects.create(organizer=self.org, user=admin, role="admin")
        self.assertEqual(self.post(f"{self.url}{r.pk}/notes/", {"text": "x"}, user=admin)
                         .status_code, 201)
        Event.objects.filter(pk=self.event.pk).update(
            locked_by_admin=False, status=Event.Status.CANCELLED
        )
        res = self.post(f"{self.url}{r.pk}/cancel/")
        self.assertEqual((res.status_code, res.json()), (409, {"code": "event_cancelled"}))

    def test_actions_need_csrf_and_post(self):
        r = add_registration(self.event, self.quota, CONFIRMED)
        client = self.client_for(self.user, csrf=False)
        self.assertEqual(client.post(f"{self.url}{r.pk}/cancel/").status_code, 403)
        self.assertEqual(self.get(f"{self.url}{r.pk}/cancel/").status_code, 405)
