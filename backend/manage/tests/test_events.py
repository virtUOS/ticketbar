# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import time, timedelta

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils.timezone import localtime, now

from events.models import Event, EventDay, InviteCode, Question, Quota, TeamMember
from events.testing import make_event, make_organizer, make_quota
from manage.tests.base import ManageTestCase
from organizers.models import LoginRule, Membership
from registrations.models import Registration, TimelineEntry
from venues.models import Venue

BASE = "/api/manage/events/"


def iso(dt):
    return dt.isoformat()


DAY = {"date": "2030-06-03", "start_time": "10:00", "duration_minutes": 120}


def add_registration(event, quota, status, *, companions=0, email=None, verified=True):
    n = Registration.objects.count() + 1
    return Registration.objects.create(
        event=event,
        quota=quota,
        name=f"Person {n}",
        email=email or f"p{n}@example.org",
        companions=companions,
        language="de",
        status=status,
        email_verified_at=now() if verified else None,
    )


class EventSetup(ManageTestCase):
    def setUp(self):
        self.hoi = make_organizer(name="HOI", slug="hoi")
        self.km = make_organizer(name="KM", slug="km")
        self.sysadmin = self.make_user(is_staff=True)
        self.hoi_admin = self.make_user()
        Membership.objects.create(organizer=self.hoi, user=self.hoi_admin, role="admin")
        self.km_admin = self.make_user()
        Membership.objects.create(organizer=self.km, user=self.km_admin, role="admin")
        self.creator = self.make_user(claims={"groups": ["hoi/orga"]})
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        self.member = self.make_user()
        self.nobody = self.make_user()
        self.aula = Venue.objects.create(
            organizer=self.hoi, name_de="Aula", street="S 1", postal_code="1", city="O"
        )
        self.km_saal = Venue.objects.create(
            organizer=self.km, name_de="KM-Saal", street="S 2", postal_code="2", city="O"
        )
        self.event = make_event(self.hoi, title_de="Sommerfest", title_en="Summer party")
        self.quota = self.event.quotas.get()
        TeamMember.objects.create(event=self.event, user=self.member)
        self.km_event = make_event(self.km, title_de="KM-Abend")

    def url(self, event=None, suffix=""):
        return f"{BASE}{(event or self.event).pk}/{suffix}"

    def new_event_data(self, **overrides):
        data = {
            "organizer": "hoi",
            "title_de": "Tag der offenen Tür",
            "title_en": "Open day",
            "summary_de": "Kurz",
            "description_de": "<p>Text</p><script>x</script>",
            "days": [DAY],
            "venue": self.aula.pk,
        }
        data.update(overrides)
        return data


class EventCreateTests(EventSetup):
    def test_create_requires_creatable_organizer(self):
        data = self.new_event_data()
        resp = self.as_user(self.nobody).post(BASE, data, format="json")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})
        resp = self.as_user(self.km_admin).post(BASE, data, format="json")
        self.assertEqual(resp.status_code, 404)
        # Admin without an OIDC subject sees the organizer but may not create.
        local_admin = self.make_user()
        local_admin.subject = ""
        local_admin.save()
        Membership.objects.create(organizer=self.hoi, user=local_admin, role="admin")
        resp = self.as_user(local_admin).post(BASE, data, format="json")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self.as_user(None).post(BASE, data, format="json").status_code, 403)
        resp = self.as_user(self.creator).post(BASE, data, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)

    def test_creator_becomes_team_member(self):
        resp = self.as_user(self.creator).post(BASE, self.new_event_data(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        event = Event.objects.get(pk=body["id"])
        self.assertTrue(TeamMember.objects.filter(event=event, user=self.creator).exists())
        self.assertEqual(event.status, Event.Status.DRAFT)
        self.assertEqual(body["status"], "draft")
        self.assertEqual(body["slug"], "tag-der-offenen-tur")
        self.assertEqual(body["organizer"], {"slug": "hoi", "name": "HOI"})
        self.assertEqual(body["title_de"], "Tag der offenen Tür")
        self.assertEqual(body["title_en"], "Open day")
        self.assertEqual(body["venue"], self.aula.pk)
        self.assertNotIn("<script>", event.description_de)
        self.assertFalse(body["locked_by_admin"])
        self.assertEqual(body["ics_sequence"], 0)

    def test_slug_is_unique_and_read_only(self):
        slugs = []
        for _ in range(3):
            resp = self.as_user(self.creator).post(BASE, self.new_event_data(), format="json")
            self.assertEqual(resp.status_code, 201, resp.content)
            slugs.append(resp.json()["slug"])
        self.assertEqual(slugs, ["tag-der-offenen-tur", "tag-der-offenen-tur-2", "tag-der-offenen-tur-3"])
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(title_de="!!!", slug="mine"), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.json()["slug"])
        self.assertNotEqual(resp.json()["slug"], "mine")
        long_title = "Sehr " * 60
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(title_de=long_title[:200]), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertLessEqual(len(resp.json()["slug"]), 50)
        event_id = resp.json()["id"]
        resp = self.as_user(self.creator).patch(
            f"{BASE}{event_id}/", {"slug": "neu", "status": "published"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.get(pk=event_id)
        self.assertNotEqual(event.slug, "neu")
        self.assertEqual(event.status, "draft")

    def test_create_validation(self):
        self.as_user(self.creator)
        resp = self.client.post(BASE, self.new_event_data(title_de=""), format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"title_de": ["blank"]})
        for venue in (self.km_saal.pk, 999999):
            resp = self.client.post(BASE, self.new_event_data(venue=venue), format="json")
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["fields"], {"venue": ["invalid"]})
        self.aula.is_active = False
        self.aula.save()
        resp = self.client.post(BASE, self.new_event_data(), format="json")
        self.assertEqual(resp.json()["fields"], {"venue": ["invalid"]})
        resp = self.client.post(
            BASE,
            self.new_event_data(
                venue=None, verification_hours=0, max_companions=21,
                promote_until_hours_before=721,
            ),
            format="json",
        )
        self.assertEqual(
            resp.json()["fields"],
            {
                "verification_hours": ["min_value"],
                "max_companions": ["max_value"],
                "promote_until_hours_before": ["max_value"],
            },
        )

    def test_create_with_days(self):
        days = [
            {"date": "2030-06-04", "start_time": "09:00", "duration_minutes": 450},
            DAY,
        ]
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(days=days), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(body["days"], [DAY, days[0]])  # sorted by date
        event = Event.objects.get(pk=body["id"])
        self.assertEqual(
            localtime(event.starts_at).strftime("%Y-%m-%d %H:%M"), "2030-06-03 10:00"
        )
        self.assertEqual(
            localtime(event.ends_at).strftime("%Y-%m-%d %H:%M"), "2030-06-04 16:30"
        )
        self.assertEqual(body["ics_sequence"], 0)
        self.assertEqual(event.days.count(), 2)

    def test_create_without_days_is_dateless_draft(self):
        data = {"organizer": "hoi", "title_de": "X"}
        resp = self.as_user(self.creator).post(BASE, data, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertIsNone(body["starts_at"])
        self.assertIsNone(body["ends_at"])
        self.assertEqual(body["days"], [])
        self.assertEqual(body["status"], "draft")
        event = Event.objects.get(pk=body["id"])
        self.assertIsNone(event.starts_at)
        self.assertEqual(event.days.count(), 0)
        self.assertEqual(body["ics_sequence"], 0)

    def test_create_with_empty_days_is_dateless_draft(self):
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(days=[]), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["days"], [])
        self.assertIsNone(resp.json()["starts_at"])

    def test_create_with_days_still_works(self):
        resp = self.as_user(self.creator).post(BASE, self.new_event_data(), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["days"], [DAY])
        self.assertIsNotNone(resp.json()["starts_at"])

    def test_create_rejects_date_out_of_range(self):
        bad = {**DAY, "date": "9999-12-31"}
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(days=[bad]), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json(), {"code": "invalid", "fields": {"days": ["date_range"]}}
        )

    def test_create_rejects_off_grid(self):
        bad = {**DAY, "start_time": "09:10"}
        resp = self.as_user(self.creator).post(
            BASE, self.new_event_data(days=[bad]), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json(), {"code": "invalid", "fields": {"days": ["start_grid"]}}
        )
        self.assertFalse(Event.objects.filter(title_de="Tag der offenen Tür").exists())

    def test_location_text_2000(self):
        self.as_user(self.creator)
        resp = self.client.post(
            BASE, self.new_event_data(location_text="x" * 2000), format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        resp = self.client.post(
            BASE, self.new_event_data(location_text="x" * 2001), format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"location_text": ["max_length"]})

    def test_create_in_english_session_with_only_german_title(self):
        data = {k: v for k, v in self.new_event_data().items() if not k.endswith("_en")}
        resp = self.as_user(self.creator).post(
            BASE, data, format="json", HTTP_ACCEPT_LANGUAGE="en"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["title_en"], "")


class EventListTests(EventSetup):
    def test_list_shows_only_managed_with_utilisation(self):
        q2 = make_quota(self.event, name="Studis", seats=5)
        add_registration(self.event, self.quota, "confirmed", companions=2)
        add_registration(self.event, self.quota, "pending", companions=1)
        add_registration(self.event, self.quota, "waitlisted", companions=1)
        add_registration(self.event, self.quota, "cancelled", companions=3)
        add_registration(self.event, q2, "waitlisted")
        other_hoi = make_event(self.hoi, title_de="Anderes")

        resp = self.as_user(self.member).get(BASE)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual([e["id"] for e in body], [self.event.pk])
        self.assertEqual(
            body[0]["quotas"],
            [
                {"id": self.quota.pk, "name": "Allgemein", "seats": 10, "held": 5,
                 "confirmed": 3, "pending": 2, "waitlisted": 2},
                {"id": q2.pk, "name": "Studis", "seats": 5, "held": 0,
                 "confirmed": 0, "pending": 0, "waitlisted": 1},
            ],
        )
        ids = {e["id"] for e in self.as_user(self.hoi_admin).get(BASE).json()}
        self.assertEqual(ids, {self.event.pk, other_hoi.pk})
        ids = {e["id"] for e in self.as_user(self.sysadmin).get(BASE).json()}
        self.assertEqual(ids, {self.event.pk, other_hoi.pk, self.km_event.pk})
        self.assertEqual(self.as_user(self.nobody).get(BASE).json(), [])

    def test_list_filters(self):
        make_event(self.hoi, title_de="Entwurf", status="draft")
        self.as_user(self.sysadmin)
        titles = {e["title_de"] for e in self.client.get(BASE, {"status": "draft"}).json()}
        self.assertEqual(titles, {"Entwurf"})
        titles = {e["title_de"] for e in self.client.get(BASE, {"organizer": "km"}).json()}
        self.assertEqual(titles, {"KM-Abend"})
        titles = {e["title_de"] for e in self.client.get(BASE, {"q": "summer"}).json()}
        self.assertEqual(titles, {"Sommerfest"})

    def test_list_query_count_is_constant(self):
        self.as_user(self.sysadmin)
        with CaptureQueriesContext(connection) as one:
            self.client.get(BASE, {"organizer": "km"})
        for i in range(3):
            event = make_event(self.km, title_de=f"KM {i}")
            make_quota(event, name="Zwei")
            add_registration(event, event.quotas.first(), "confirmed")
        with CaptureQueriesContext(connection) as many:
            resp = self.client.get(BASE, {"organizer": "km"})
        self.assertEqual(len(resp.json()), 4)
        self.assertEqual(len(one), len(many))


class EventDetailTests(EventSetup):
    def test_detail_and_patch(self):
        self.as_user(self.member)
        resp = self.client.get(self.url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["title_en"], "Summer party")
        resp = self.client.patch(
            self.url(),
            {"title_en": "Summer fest", "venue": self.aula.pk, "max_companions": 2},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.event.refresh_from_db()
        self.assertEqual(self.event.title_en, "Summer fest")
        self.assertEqual(self.event.title_de, "Sommerfest")
        self.assertEqual(self.event.venue, self.aula)
        self.assertEqual(resp.json()["ics_sequence"], 1)
        resp = self.client.patch(self.url(), {"venue": self.km_saal.pk}, format="json")
        self.assertEqual(resp.json()["fields"], {"venue": ["invalid"]})
        # An inactive venue already set stays valid when not sent again.
        self.aula.is_active = False
        self.aula.save()
        resp = self.client.patch(self.url(), {"summary_de": "Neu"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)

    def test_listed_can_be_switched_off(self):
        self.as_user(self.member)
        self.assertTrue(self.client.get(self.url()).json()["listed"])
        resp = self.client.patch(self.url(), {"listed": False}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertFalse(resp.json()["listed"])
        self.event.refresh_from_db()
        self.assertFalse(self.event.listed)

    def _published_with_registration(self):
        self.event.status = Event.Status.PUBLISHED
        self.event.save()
        add_registration(self.event, self.quota, "confirmed")

    def _change_mails(self):
        return [
            t.data["changes"]
            for t in TimelineEntry.objects.filter(
                registration__event=self.event, kind=TimelineEntry.Kind.EVENT_CHANGED
            )
        ]

    def _days_payload(self):
        return [
            {"date": d.date.isoformat(), "start_time": d.start_time.strftime("%H:%M"),
             "duration_minutes": d.duration_minutes}
            for d in self.event.days.all()
        ]

    def test_patch_days_sends_change_mail(self):
        self._published_with_registration()
        first = self.event.days.get()
        day1 = {"date": first.date.isoformat(), "start_time": "10:00", "duration_minutes": 60}
        day2 = {"date": (first.date + timedelta(days=1)).isoformat(),
                "start_time": "09:00", "duration_minutes": 60}
        self.as_user(self.member)
        resp = self.client.patch(self.url(), {"days": [day1, day2]}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(self._change_mails(), [["time"]])
        # Same days again: nothing changes, no mail.
        resp = self.client.patch(self.url(), {"days": [day1, day2]}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(len(self._change_mails()), 1)

    def test_patch_middle_day_keeps_bounds_but_sends_mail(self):
        self._published_with_registration()
        first = self.event.days.get().date
        days = [
            {"date": (first + timedelta(days=i)).isoformat(), "start_time": "10:00",
             "duration_minutes": 60}
            for i in range(3)
        ]
        self.as_user(self.member)
        self.assertEqual(
            self.client.patch(self.url(), {"days": days}, format="json").status_code, 200
        )
        self.event.refresh_from_db()
        bounds, sequence = (self.event.starts_at, self.event.ends_at), self.event.ics_sequence
        days[1]["start_time"] = "11:00"  # outer bounds stay identical
        resp = self.client.patch(self.url(), {"days": days}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.event.refresh_from_db()
        self.assertEqual((self.event.starts_at, self.event.ends_at), bounds)
        self.assertGreater(self.event.ics_sequence, sequence)
        self.assertEqual(self._change_mails(), [["time"], ["time"]])

    def test_patch_incomplete_day_400(self):
        resp = self.as_user(self.member).patch(
            self.url(), {"days": [{"date": "2030-06-03"}]}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"days": ["required"]}})

    def test_patch_unchanged_legacy_days_ok(self):
        day = self.event.days.get()
        EventDay.objects.filter(pk=day.pk).update(
            start_time=time(14, 7), duration_minutes=165
        )
        resp = self.as_user(self.member).patch(
            self.url(), {"title_de": "Neu", "days": self._days_payload()}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)

    def test_patch_days_with_place_sends_one_mail(self):
        self._published_with_registration()
        first = self.event.days.get()
        day1 = {"date": first.date.isoformat(), "start_time": "10:00", "duration_minutes": 60}
        resp = self.as_user(self.member).patch(
            self.url(), {"days": [day1], "venue": self.aula.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(self._change_mails(), [["time", "place"]])

    def test_patch_days_errors(self):
        self.as_user(self.member)
        resp = self.client.patch(self.url(), {"days": []}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"days": ["required"]}})
        bad = {**self._days_payload()[0], "start_time": "10:00", "duration_minutes": 725}
        resp = self.client.patch(self.url(), {"days": [bad]}, format="json")
        self.assertEqual(resp.json()["fields"], {"days": ["duration_grid", "duration_range"]})

    def test_patch_without_days_keeps_legacy_day(self):
        self._published_with_registration()
        day = self.event.days.get()
        EventDay.objects.filter(pk=day.pk).update(
            start_time=time(14, 7), duration_minutes=165
        )
        before = self._days_payload()
        resp = self.as_user(self.member).patch(
            self.url(), {"title_de": "Neu"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(
            resp.json()["days"],
            [{"date": day.date.isoformat(), "start_time": "14:07", "duration_minutes": 165}],
        )
        self.assertEqual(self._days_payload(), before)
        self.assertEqual(self._change_mails(), [])

    def test_starts_at_is_read_only(self):
        before = (self.event.starts_at, self.event.ends_at)
        resp = self.as_user(self.member).patch(
            self.url(),
            {"starts_at": iso(self.event.starts_at + timedelta(days=1)), "title_de": "X"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)  # silently ignored
        self.event.refresh_from_db()
        self.assertEqual((self.event.starts_at, self.event.ends_at), before)
        self.assertEqual(self.event.title_de, "X")

    def test_foreign_organizer_gets_404_everywhere(self):
        question = Question.objects.create(event=self.km_event, label_de="Essen?", kind="bool")
        km_quota = self.km_event.quotas.get()
        for user in (self.hoi_admin, self.member, self.creator, self.nobody):
            self.as_user(user)
            checks = [
                ("get", self.url(self.km_event)),
                ("patch", self.url(self.km_event)),
                ("delete", self.url(self.km_event)),
                ("get", self.url(self.km_event, "quotas/")),
                ("post", self.url(self.km_event, "quotas/")),
                ("patch", self.url(self.km_event, f"quotas/{km_quota.pk}/")),
                ("delete", self.url(self.km_event, f"quotas/{km_quota.pk}/")),
                ("get", self.url(self.km_event, "questions/")),
                ("post", self.url(self.km_event, "questions/")),
                ("patch", self.url(self.km_event, f"questions/{question.pk}/")),
                ("delete", self.url(self.km_event, f"questions/{question.pk}/")),
            ] + [
                ("post", self.url(self.km_event, f"{action}/"))
                for action in (
                    "publish", "pause", "resume", "end", "cancel", "lock", "unlock", "copy",
                )
            ]
            for method, url in checks:
                resp = getattr(self.client, method)(url, {}, format="json")
                self.assertEqual(resp.status_code, 404, (user, method, url))
                self.assertEqual(resp.json(), {"code": "not_found"})
        self.assertEqual(self.as_user(None).get(self.url(self.km_event)).status_code, 403)
        self.assertEqual(self.as_user(self.member).get(f"{BASE}999999/").status_code, 404)

    def test_sub_resources_are_scoped_to_their_event(self):
        other = make_event(self.hoi, title_de="Zweites")
        other_quota = other.quotas.get()
        other_question = Question.objects.create(event=other, label_de="Frage", kind="bool")
        self.as_user(self.hoi_admin)
        for suffix in (f"quotas/{other_quota.pk}/", f"questions/{other_question.pk}/"):
            for method in ("patch", "delete"):
                resp = getattr(self.client, method)(self.url(suffix=suffix), {}, format="json")
                self.assertEqual(resp.status_code, 404, (method, suffix))


class TransitionTests(EventSetup):
    def action(self, name, user=None, event=None):
        return self.as_user(user or self.member).post(self.url(event, f"{name}/"), format="json")

    def test_publish_requires_quota_and_future_start(self):
        self.event.status = Event.Status.DRAFT
        self.event.save()
        self.quota.delete()
        past = now() - timedelta(days=1)
        Event.objects.filter(pk=self.event.pk).update(
            starts_at=past, ends_at=past + timedelta(hours=1)
        )
        resp = self.action("publish")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(
            resp.json(),
            {"code": "not_publishable", "fields": {"quotas": ["required"], "starts_at": ["in_past"]}},
        )
        make_quota(self.event)
        resp = self.action("publish")
        self.assertEqual(resp.json(), {"code": "not_publishable", "fields": {"starts_at": ["in_past"]}})
        future = now() + timedelta(days=1)
        Event.objects.filter(pk=self.event.pk).update(
            starts_at=future, ends_at=future + timedelta(hours=1)
        )
        resp = self.action("publish")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["status"], "published")

    def test_transitions_matrix(self):
        allowed = {
            ("draft", "publish"): "published",
            ("published", "pause"): "paused",
            ("paused", "resume"): "published",
            ("published", "end"): "ended",
            ("paused", "end"): "ended",
        }
        for start in ("draft", "published", "paused", "ended", "cancelled"):
            for action in ("publish", "pause", "resume", "end"):
                Event.objects.filter(pk=self.event.pk).update(status=start)
                resp = self.action(action)
                expected = allowed.get((start, action))
                self.event.refresh_from_db()
                if expected:
                    self.assertEqual(resp.status_code, 200, (start, action, resp.content))
                    self.assertEqual(self.event.status, expected)
                else:
                    self.assertEqual(resp.status_code, 409, (start, action))
                    code = "event_cancelled" if start == "cancelled" else "invalid_transition"
                    self.assertEqual(resp.json(), {"code": code})
                    self.assertEqual(self.event.status, start)

    def test_cancel(self):
        registration = add_registration(self.event, self.quota, "confirmed")
        resp = self.action("cancel")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["status"], "cancelled")
        registration.refresh_from_db()
        self.assertEqual(registration.status, "cancelled")
        resp = self.action("cancel")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "event_cancelled"})

    def test_lock_only_admin(self):
        resp = self.action("lock", self.member)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})
        resp = self.action("lock", self.hoi_admin)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.json()["locked_by_admin"])
        self.event.refresh_from_db()
        self.assertTrue(self.event.locked_by_admin)
        self.assertEqual(self.action("unlock", self.member).status_code, 403)
        resp = self.action("unlock", self.sysadmin)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["locked_by_admin"])
        # Not visible stays 404, never 403.
        self.assertEqual(self.action("lock", self.km_admin).status_code, 404)

    def test_get_does_not_change_state(self):
        resp = self.as_user(self.member).get(self.url(suffix="pause/"))
        self.assertEqual(resp.status_code, 405)
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, "published")


class DeleteTests(EventSetup):
    def test_delete_without_registrations(self):
        self.assertEqual(self.as_user(self.member).delete(self.url()).status_code, 403)
        resp = self.as_user(self.hoi_admin).delete(self.url())
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_delete_with_registrations_requires_title(self):
        add_registration(self.event, self.quota, "confirmed")
        add_registration(self.event, self.quota, "cancelled")
        self.as_user(self.hoi_admin)
        resp = self.client.delete(self.url())
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "confirmation_required"})
        resp = self.client.delete(self.url(), {"confirm_title": "Summer party"}, format="json")
        self.assertEqual(resp.status_code, 409)
        resp = self.client.delete(
            self.url(), {"confirm_title": "Summer party"}, format="json",
            HTTP_ACCEPT_LANGUAGE="en",
        )
        self.assertEqual(resp.status_code, 409)
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())
        resp = self.as_user(self.sysadmin).delete(
            self.url(), {"confirm_title": "Sommerfest"}, format="json"
        )
        self.assertEqual(resp.status_code, 204, resp.content)
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())
        self.assertFalse(Registration.objects.filter(event_id=self.event.pk).exists())
        self.assertFalse(Quota.objects.filter(event_id=self.event.pk).exists())


class QuotaTests(EventSetup):
    def quota_url(self, quota=None):
        return self.url(suffix=f"quotas/{(quota or self.quota).pk}/")

    def test_list_and_create(self):
        add_registration(self.event, self.quota, "confirmed", companions=1)
        self.as_user(self.member)
        resp = self.client.get(self.url(suffix="quotas/"))
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body), 1)
        self.assertEqual(body[0]["held"], 2)
        self.assertEqual(body[0]["confirmed"], 2)
        resp = self.client.post(
            self.url(suffix="quotas/"),
            {"name": "Einladung", "seats": 5, "access": "code", "acceptance": "auto_until",
             "auto_limit": 3, "position": 2},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["held"], 0)
        self.assertEqual(self.event.quotas.count(), 2)
        resp = self.client.post(
            self.url(suffix="quotas/"),
            {"name": "X", "seats": 5, "acceptance": "auto_until", "auto_limit": 6},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"auto_limit": ["auto_limit_range"]})

    def post_quota(self, **extra):
        return self.as_user(self.member).post(
            self.url(suffix="quotas/"), {"name": "Uni", "seats": 5, **extra}, format="json"
        )

    def test_quota_uni_rule_roundtrip(self):
        resp = self.post_quota(
            uni_only=True, uni_all_accounts=False, uni_claim_key="eduPersonAffiliation",
            uni_claim_values=["employee", " employee"],
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(body["uni_claim_values"], ["employee"])
        self.assertEqual(body["uni_claim_key"], "eduPersonAffiliation")
        quota = Quota.objects.get(pk=body["id"])
        self.assertTrue(quota.uni_only)
        self.assertFalse(quota.uni_all_accounts)
        resp = self.client.patch(
            self.quota_url(quota), {"uni_claim_values": ["student"]}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["uni_claim_values"], ["student"])
        self.assertEqual(resp.json()["uni_claim_key"], "eduPersonAffiliation")

    def test_quota_uni_rule_requires_values(self):
        resp = self.post_quota(
            uni_only=True, uni_all_accounts=False, uni_claim_key="k", uni_claim_values=[]
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"uni_claim_values": ["required"]})
        resp = self.post_quota(uni_only=True, uni_all_accounts=False)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json()["fields"],
            {"uni_claim_key": ["required"], "uni_claim_values": ["required"]},
        )

    def test_quota_uni_all_accounts_clears_claims(self):
        resp = self.post_quota(
            uni_only=True, uni_all_accounts=True, uni_claim_key="k", uni_claim_values=["a"]
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        quota = Quota.objects.get(pk=resp.json()["id"])
        self.assertEqual((quota.uni_claim_key, quota.uni_claim_values), ("", []))
        resp = self.post_quota(
            uni_only=False, uni_all_accounts=False, uni_claim_key="k", uni_claim_values=["a"]
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        quota = Quota.objects.get(pk=resp.json()["id"])
        self.assertEqual((quota.uni_claim_key, quota.uni_claim_values), ("", []))

    def test_quota_uni_defaults(self):
        resp = self.post_quota()
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertFalse(resp.json()["uni_only"])
        self.assertTrue(resp.json()["uni_all_accounts"])

    def test_quota_uni_switch_with_waitlist_409(self):
        add_registration(self.event, self.quota, "waitlisted")
        resp = self.as_user(self.member).patch(
            self.quota_url(), {"uni_only": True}, format="json"
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "quota_has_waitlist"})

    def test_release_to_must_be_same_event(self):
        foreign = self.km_event.quotas.get()
        resp = self.as_user(self.member).post(
            self.url(suffix="quotas/"),
            {"name": "X", "seats": 5, "release_to": foreign.pk, "release_at": iso(now())},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("release_to", resp.json()["fields"])
        resp = self.client.post(
            self.url(suffix="quotas/"),
            {"name": "X", "seats": 5, "release_to": self.quota.pk, "release_at": iso(now())},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertEqual(resp.json()["release_to"], self.quota.pk)

    def test_seats_below_held_409(self):
        add_registration(self.event, self.quota, "confirmed", companions=2)
        add_registration(self.event, self.quota, "pending", companions=1)
        add_registration(self.event, self.quota, "waitlisted", companions=4)
        self.as_user(self.member)
        resp = self.client.patch(self.quota_url(), {"seats": 4}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "seats_below_held"})
        self.quota.refresh_from_db()
        self.assertEqual(self.quota.seats, 10)
        resp = self.client.patch(self.quota_url(), {"seats": 5, "name": "Neu"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["seats"], 5)
        self.assertEqual(resp.json()["name"], "Neu")

    def test_quota_in_use_409(self):
        q2 = make_quota(self.event, name="Leer")
        add_registration(self.event, self.quota, "cancelled")
        self.as_user(self.member)
        resp = self.client.delete(self.quota_url())
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "quota_in_use"})
        resp = self.client.delete(self.quota_url(q2))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Quota.objects.filter(pk=q2.pk).exists())

    def test_quota_growth_promotes_waiting(self):
        self.quota.seats = 1
        self.quota.save()
        add_registration(self.event, self.quota, "confirmed")
        waiter = add_registration(self.event, self.quota, "waitlisted", verified=True)
        unverified = add_registration(self.event, self.quota, "waitlisted", verified=False)
        resp = self.as_user(self.member).patch(self.quota_url(), {"seats": 2}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        waiter.refresh_from_db()
        unverified.refresh_from_db()
        self.assertEqual(waiter.status, "confirmed")
        self.assertEqual(unverified.status, "waitlisted")
        self.assertEqual(resp.json()["held"], 2)
        self.assertEqual(resp.json()["waitlisted"], 1)

    def test_released_quota_with_zero_seats_can_be_edited(self):
        q = make_quota(
            self.event, name="Frei", seats=0, acceptance="auto_until", auto_limit=0
        )
        resp = self.as_user(self.member).patch(
            self.quota_url(q), {"name": "Freigegeben"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)


class QuestionTests(EventSetup):
    def test_crud(self):
        self.as_user(self.member)
        url = self.url(suffix="questions/")
        resp = self.client.post(
            url,
            {"label_de": "Essen?", "label_en": "Food?", "kind": "choice",
             "options": ["Vegan", "Alles"], "required": True},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        qid = resp.json()["id"]
        self.assertEqual(resp.json()["label_en"], "Food?")
        resp = self.client.post(url, {"label_de": "Wahl", "kind": "choice", "options": ["a"]},
                                format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"options": ["options_required"]})
        resp = self.client.post(url, {"kind": "bool"}, format="json")
        self.assertEqual(resp.json()["fields"], {"label_de": ["required"]})
        self.assertEqual([q["id"] for q in self.client.get(url).json()], [qid])
        resp = self.client.patch(f"{url}{qid}/", {"label_de": "Verpflegung?"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(Question.objects.get(pk=qid).label_de, "Verpflegung?")
        resp = self.client.delete(f"{url}{qid}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Question.objects.filter(pk=qid).exists())


class QuestionHintTests(EventSetup):
    def test_question_hint_and_options_en_roundtrip(self):
        question = Question.objects.create(
            event=self.event, label_de="Essen?", kind="choice", options=["a", "b"]
        )
        url = self.url(suffix=f"questions/{question.pk}/")
        resp = self.as_user(self.member).patch(
            url,
            {"hint_de": "Hinweis", "hint_en": "Hint", "options_en": ["A", "B"]},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        listed = self.client.get(self.url(suffix="questions/")).json()[0]
        self.assertEqual(listed["hint_de"], "Hinweis")
        self.assertEqual(listed["hint_en"], "Hint")
        self.assertEqual(listed["options_en"], ["A", "B"])


class QuestionOtherTests(EventSetup):
    def test_allow_other_on_text_rejected(self):
        question = Question.objects.create(event=self.event, label_de="Frei", kind="text")
        resp = self.as_user(self.member).patch(
            self.url(suffix=f"questions/{question.pk}/"), {"allow_other": True}, format="json"
        )
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertEqual(resp.json()["fields"]["allow_other"], ["allow_other_kind"])

    def test_in_form_and_allow_other_roundtrip_and_copy(self):
        question = Question.objects.create(
            event=self.event, label_de="Essen?", kind="choice", options=["a", "b"]
        )
        resp = self.as_user(self.member).patch(
            self.url(suffix=f"questions/{question.pk}/"),
            {"allow_other": True, "in_form": False}, format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual((resp.json()["allow_other"], resp.json()["in_form"]), (True, False))
        TeamMember.objects.create(event=self.event, user=self.creator)
        resp = self.as_user(self.creator).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        q = Event.objects.get(pk=resp.json()["id"]).questions.get()
        self.assertEqual((q.allow_other, q.in_form), (True, False))


class CopyTests(EventSetup):
    def test_copy_event_copies_hint_and_options_en(self):
        Question.objects.create(
            event=self.event, label_de="Essen?", hint_de="Bitte wählen", hint_en="Please pick",
            kind="choice", options=["a", "b"], options_en=["x", "y"],
        )
        TeamMember.objects.create(event=self.event, user=self.creator)
        resp = self.as_user(self.creator).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        q = Event.objects.get(pk=resp.json()["id"]).questions.get()
        self.assertEqual((q.hint_de, q.hint_en), ("Bitte wählen", "Please pick"))
        self.assertEqual(q.options_en, ["x", "y"])

    def test_copy_keeps_listed(self):
        self.event.listed = False
        self.event.save()
        TeamMember.objects.create(event=self.event, user=self.creator)
        resp = self.as_user(self.creator).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertFalse(Event.objects.get(pk=resp.json()["id"]).listed)

    def test_copy_event(self):
        self.event.summary_en = "Short"
        self.event.description_de = "<p>Beschreibung</p>"
        self.event.max_companions = 2
        self.event.venue = self.aula
        self.event.save()
        target = make_quota(self.event, name="Rest", seats=3)
        Quota.objects.filter(pk=self.quota.pk).update(
            release_to=target, release_at=now(), released_at=now()
        )
        InviteCode.objects.create(quota=self.quota, code="ABCDEFGH", kind="shared", max_uses=5)
        Question.objects.create(
            event=self.event, label_de="Essen?", label_en="Food?", kind="choice",
            options=["a", "b"], required=True, position=3,
        )
        add_registration(self.event, self.quota, "confirmed")
        resp = self.as_user(self.creator).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 404)  # creator is not in this event's team

        # Team membership alone is not enough: copying creates an event.
        resp = self.as_user(self.member).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})
        TeamMember.objects.create(event=self.event, user=self.creator)
        resp = self.as_user(self.creator).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        copy = Event.objects.get(pk=resp.json()["id"])
        self.assertNotEqual(copy.pk, self.event.pk)
        self.assertEqual(copy.status, "draft")
        self.assertEqual(copy.slug, "sommerfest")
        self.assertEqual(copy.title_de, "Sommerfest")
        self.assertEqual(copy.title_en, "Summer party")
        self.assertEqual(copy.summary_en, "Short")
        self.assertEqual(copy.description_de, "<p>Beschreibung</p>")
        self.assertEqual(copy.starts_at, self.event.starts_at)
        self.assertEqual(
            list(copy.days.values_list("date", "start_time", "duration_minutes")),
            list(self.event.days.values_list("date", "start_time", "duration_minutes")),
        )
        self.assertEqual(copy.venue, self.aula)
        self.assertEqual(copy.max_companions, 2)
        self.assertEqual(copy.ics_sequence, 0)
        self.assertFalse(copy.locked_by_admin)
        quotas = list(copy.quotas.order_by("position"))
        self.assertEqual([q.name for q in quotas], ["Allgemein", "Rest"])
        self.assertEqual(quotas[0].release_to, quotas[1])
        self.assertIsNone(quotas[0].released_at)
        self.assertIsNotNone(quotas[0].release_at)
        self.assertFalse(InviteCode.objects.filter(quota__event=copy).exists())
        self.assertFalse(Registration.objects.filter(event=copy).exists())
        question = copy.questions.get()
        self.assertEqual(
            (question.label_de, question.label_en, question.options, question.required, question.position),
            ("Essen?", "Food?", ["a", "b"], True, 3),
        )
        self.assertEqual(
            set(copy.team.values_list("user_id", flat=True)), {self.member.pk, self.creator.pk}
        )
        resp = self.as_user(self.hoi_admin).post(self.url(suffix="copy/"), format="json")
        copy2 = Event.objects.get(pk=resp.json()["id"])
        self.assertEqual(copy2.slug, "sommerfest-2")
        self.assertEqual(
            set(copy2.team.values_list("user_id", flat=True)), {self.member.pk, self.creator.pk, self.hoi_admin.pk}
        )

    def test_copy_drops_inactive_venue(self):
        self.event.venue = self.aula
        self.event.location_text = "Hinterhof"
        self.event.save()
        self.aula.is_active = False
        self.aula.save()
        resp = self.as_user(self.hoi_admin).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        copy = Event.objects.get(pk=resp.json()["id"])
        self.assertIsNone(copy.venue)
        self.assertEqual(copy.location_text, "Hinterhof")


class LockedAndCancelledTests(EventSetup):
    def setUp(self):
        super().setUp()
        TeamMember.objects.create(event=self.event, user=self.creator)
        self.question = Question.objects.create(event=self.event, label_de="F", kind="bool")

    def writes(self):
        quota = f"quotas/{self.quota.pk}/"
        question = f"questions/{self.question.pk}/"
        return [
            ("patch", "", {"summary_de": "x"}),
            ("post", "quotas/", {"name": "Neu", "seats": 1}),
            ("patch", quota, {"name": "Neu"}),
            ("delete", quota, None),
            ("post", "questions/", {"label_de": "Neu", "kind": "bool"}),
            ("patch", question, {"label_de": "Neu"}),
            ("delete", question, None),
            ("post", "publish/", None),
            ("post", "pause/", None),
            ("post", "resume/", None),
            ("post", "end/", None),
            ("post", "cancel/", None),
            ("post", "copy/", None),
        ]

    def test_locked_event_is_read_only_for_non_admins(self):
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        for user in (self.member, self.creator):
            self.as_user(user)
            self.assertEqual(self.client.get(self.url()).status_code, 200)
            self.assertEqual(self.client.get(self.url(suffix="quotas/")).status_code, 200)
            for method, suffix, body in self.writes():
                resp = getattr(self.client, method)(self.url(suffix=suffix), body, format="json")
                self.assertEqual(resp.status_code, 403, (user, method, suffix))
                self.assertEqual(resp.json(), {"code": "event_locked"}, (method, suffix))
        self.event.refresh_from_db()
        self.assertEqual(self.event.status, "published")
        # Admins still write.
        self.as_user(self.hoi_admin)
        resp = self.client.patch(self.url(), {"summary_de": "Admin"}, format="json")
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(self.url(suffix=f"quotas/{self.quota.pk}/"), {"seats": 12},
                                 format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(self.client.post(self.url(suffix="copy/")).status_code, 201)
        self.assertEqual(self.as_user(self.sysadmin).post(self.url(suffix="pause/")).status_code, 200)

    def test_cancelled_event_is_read_only(self):
        Event.objects.filter(pk=self.event.pk).update(status="cancelled")
        for user in (self.member, self.hoi_admin, self.sysadmin):
            self.as_user(user)
            for method, suffix, body in self.writes():
                if suffix == "copy/":
                    continue
                resp = getattr(self.client, method)(self.url(suffix=suffix), body, format="json")
                self.assertEqual(resp.status_code, 409, (user, method, suffix))
                self.assertEqual(resp.json(), {"code": "event_cancelled"}, (method, suffix))
        self.assertEqual(self.as_user(self.creator).post(self.url(suffix="copy/")).status_code, 201)
        self.assertEqual(self.as_user(self.hoi_admin).delete(self.url()).status_code, 204)

    def test_ended_event_stays_editable(self):
        Event.objects.filter(pk=self.event.pk).update(status="ended")
        resp = self.as_user(self.member).patch(self.url(), {"summary_de": "Nachlese"}, format="json")
        self.assertEqual(resp.status_code, 200)


class DeleteServiceTests(EventSetup):
    def _inquire(self):
        from registrations.inquiries import send_inquiry

        question = Question.objects.create(
            event=self.event, label_de="Essen?", kind="text", in_form=False
        )
        add_registration(self.event, self.quota, "confirmed")
        send_inquiry(
            self.event, question, author=None, audience="statuses", statuses=["confirmed"]
        )

    def test_event_with_inquiry_can_be_deleted(self):
        from registrations import services
        from registrations.models import Inquiry

        self._inquire()
        services.delete_event(self.event, actor=self.hoi_admin, confirm_title="Sommerfest")
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())
        self.assertFalse(Inquiry.objects.exists())

    def test_api_delete_event_with_inquiry(self):
        self._inquire()
        resp = self.as_user(self.hoi_admin).delete(
            self.url(), {"confirm_title": "Sommerfest"}, format="json"
        )
        self.assertEqual(resp.status_code, 204, resp.content)
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_confirmation_is_checked_inside_the_service(self):
        from registrations import services

        add_registration(self.event, self.quota, "confirmed")
        for title in (None, "Summer party"):
            with self.assertRaises(services.RegistrationError) as cm:
                services.delete_event(self.event, actor=self.hoi_admin, confirm_title=title)
            self.assertEqual(cm.exception.code, "confirmation_required")
        services.delete_event(self.event, actor=self.hoi_admin, confirm_title="Sommerfest")
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())

    def test_confirmation_falls_back_to_english_title_then_slug(self):
        from registrations import services

        add_registration(self.event, self.quota, "confirmed")
        Event.objects.filter(pk=self.event.pk).update(title_de="", title_en="Summer party")
        for title in ("", None, self.event.slug):
            with self.assertRaises(services.RegistrationError):
                services.delete_event(self.event, actor=self.hoi_admin, confirm_title=title)
        other = make_event(self.event.organizer, slug="ohne-titel")
        add_registration(other, other.quotas.get(), "confirmed")
        Event.objects.filter(pk=other.pk).update(title_de="", title_en="")
        for title in ("", None):
            with self.assertRaises(services.RegistrationError):
                services.delete_event(other, actor=self.hoi_admin, confirm_title=title)
        services.delete_event(other, actor=self.hoi_admin, confirm_title="ohne-titel")
        self.assertFalse(Event.objects.filter(pk=other.pk).exists())
        services.delete_event(self.event, actor=self.hoi_admin, confirm_title="Summer party")
        self.assertFalse(Event.objects.filter(pk=self.event.pk).exists())


class QuestionKindTests(EventSetup):
    def test_kind_change_with_answers_409(self):
        question = Question.objects.create(
            event=self.event, label_de="Essen?", kind="choice", options=["a", "b"]
        )
        other = Question.objects.create(event=self.event, label_de="Frei", kind="text")
        registration = add_registration(self.event, self.quota, "cancelled")
        registration.answers = {str(question.pk): "a"}
        registration.save()
        self.as_user(self.member)
        url = self.url(suffix=f"questions/{question.pk}/")
        resp = self.client.patch(url, {"kind": "multi"}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "question_in_use"})
        resp = self.client.patch(
            url, {"kind": "choice", "options": ["a", "b", "c"], "label_de": "Verpflegung?"},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        resp = self.client.patch(
            self.url(suffix=f"questions/{other.pk}/"), {"kind": "bool"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)


class QuotaPromotionTests(EventSetup):
    def test_any_quota_update_promotes(self):
        # Waiter stuck although a seat is free (e.g. after a manual fix).
        self.quota.seats = 1
        self.quota.save()
        waiter = add_registration(self.event, self.quota, "waitlisted")
        resp = self.as_user(self.member).patch(
            self.url(suffix=f"quotas/{self.quota.pk}/"), {"name": "Umbenannt"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        waiter.refresh_from_db()
        self.assertEqual(waiter.status, "confirmed")


class NonObjectBodyTests(EventSetup):
    def test_non_object_json_body_is_invalid_json(self):
        self.as_user(self.hoi_admin)
        cases = [
            ("post", BASE),
            ("patch", self.url()),
            ("delete", self.url()),
            ("post", self.url(suffix="quotas/")),
            ("patch", self.url(suffix=f"quotas/{self.quota.pk}/")),
            ("post", self.url(suffix="questions/")),
            ("post", "/api/manage/venues/"),
        ]
        for body in ("[1, 2]", "3", '"x"', "null"):
            for method, url in cases:
                resp = getattr(self.client, method)(url, body, content_type="application/json")
                self.assertEqual(resp.status_code, 400, (method, url, body))
                self.assertEqual(resp.json(), {"code": "invalid_json"})
        self.assertTrue(Event.objects.filter(pk=self.event.pk).exists())


class EventReminderSettingsTests(EventSetup):
    def setUp(self):
        super().setUp()
        TeamMember.objects.create(event=self.event, user=self.creator)
        self.as_user(self.creator)

    def patch(self, **data):
        return self.client.patch(f"{BASE}{self.event.pk}/", data, format="json")

    def test_reminder_days_invalid(self):
        for bad in ([3, 3], [0], [61], [1, 2, 3, 4], "7", [True], [1.5], ["1"]):
            resp = self.patch(reminder_days=bad)
            self.assertEqual(resp.status_code, 400, bad)
            self.assertEqual(
                resp.json(), {"code": "invalid", "fields": {"reminder_days": ["invalid"]}}, bad
            )

    def test_reminder_days_valid(self):
        self.assertEqual(self.patch(reminder_days=[]).status_code, 200)
        resp = self.patch(reminder_days=[14, 3, 1])
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["reminder_days"], [14, 3, 1])

    def test_request_must_be_after_deadline(self):
        resp = self.patch(attendance_request_days=2)  # stored deadline is 2
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"attendance_deadline_days": ["not_before_request"]})
        resp = self.patch(attendance_deadline_days=5)  # stored request is 5
        self.assertEqual(resp.json()["fields"], {"attendance_deadline_days": ["not_before_request"]})
        resp = self.patch(attendance_request_days=10, attendance_deadline_days=3)
        self.assertEqual(resp.status_code, 200, resp.content)

    def test_attendance_ranges(self):
        for field, bad in (
            ("attendance_request_days", 0),
            ("attendance_request_days", 61),
            ("attendance_deadline_days", 0),
            ("attendance_deadline_days", 60),
        ):
            resp = self.patch(**{field: bad})
            self.assertEqual(resp.status_code, 400, (field, bad))
            self.assertIn(field, resp.json()["fields"])

    def test_defaults_and_copy(self):
        data = self.client.get(f"{BASE}{self.event.pk}/").json()
        self.assertEqual(data["reminder_days"], [7, 1])
        self.assertIs(data["attendance_enabled"], False)
        self.assertEqual((data["attendance_request_days"], data["attendance_deadline_days"]), (5, 2))
        self.assertEqual(
            self.patch(
                reminder_days=[2], attendance_enabled=True,
                attendance_request_days=9, attendance_deadline_days=4,
            ).status_code,
            200,
        )
        resp = self.client.post(f"{BASE}{self.event.pk}/copy/", format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        copy = Event.objects.get(pk=resp.json()["id"])
        self.assertEqual(
            (copy.reminder_days, copy.attendance_enabled, copy.attendance_request_days,
             copy.attendance_deadline_days),
            ([2], True, 9, 4),
        )


class DatelessDraftTests(EventSetup):
    def make_dateless(self, **overrides):
        event = Event.objects.create(
            organizer=self.hoi, slug="ohne-termin", title="Ohne Termin",
            status=Event.Status.DRAFT, **overrides,
        )
        TeamMember.objects.create(event=event, user=self.member)
        return event

    def test_publish_dateless_draft_is_not_publishable(self):
        event = self.make_dateless()
        make_quota(event)
        resp = self.as_user(self.member).post(self.url(event, "publish/"), format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(
            resp.json(), {"code": "not_publishable", "fields": {"days": ["required"]}}
        )
        event.refresh_from_db()
        self.assertEqual(event.status, Event.Status.DRAFT)

    def test_publish_dateless_draft_without_quota_lists_both(self):
        event = self.make_dateless()
        resp = self.as_user(self.member).post(self.url(event, "publish/"), format="json")
        self.assertEqual(
            resp.json()["fields"], {"quotas": ["required"], "days": ["required"]}
        )

    def test_patch_days_empty_after_set_is_invalid(self):
        resp = self.as_user(self.member).patch(self.url(), {"days": []}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["code"], "invalid")
        self.assertIn("required", resp.json()["fields"]["days"])

    def test_patch_first_days_on_dateless_draft_sets_bounds(self):
        event = self.make_dateless()
        resp = self.as_user(self.member).patch(
            self.url(event), {"days": [DAY]}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertIsNotNone(body["starts_at"])
        self.assertEqual(body["days"], [DAY])
        event.refresh_from_db()
        self.assertEqual(
            localtime(event.starts_at).strftime("%Y-%m-%d %H:%M"), "2030-06-03 10:00"
        )

    def test_patch_other_fields_on_dateless_draft(self):
        event = self.make_dateless()
        resp = self.as_user(self.member).patch(
            self.url(event), {"title_de": "Neu"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertIsNone(resp.json()["starts_at"])

    def test_list_puts_dateless_drafts_last(self):
        dateless = self.make_dateless()
        later = make_event(self.hoi, title_de="Später")
        ids = [e["id"] for e in self.as_user(self.hoi_admin).get(BASE).json()]
        self.assertEqual(ids[-1], dateless.pk)
        self.assertIn(self.event.pk, ids)
        self.assertIn(later.pk, ids)

    def test_copy_dateless_draft(self):
        event = self.make_dateless()
        make_quota(event)
        resp = self.as_user(self.hoi_admin).post(self.url(event, "copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertIsNone(resp.json()["starts_at"])
        self.assertEqual(resp.json()["days"], [])
        self.assertEqual(resp.json()["status"], "draft")

    def test_detail_of_dateless_draft_is_readable_and_closed_for_registration(self):
        event = self.make_dateless()
        resp = self.as_user(self.member).get(self.url(event))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(event.is_open_for_registration(now()))


class PreviewTokenTests(EventSetup):
    def test_team_member_gets_token(self):
        self.as_user(self.member)
        resp = self.client.get(self.url(suffix="preview-token/"))
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertTrue(resp.json()["token"])

    def test_no_access_matches_detail_status(self):
        self.as_user(self.nobody)
        detail = self.client.get(self.url()).status_code
        resp = self.client.get(self.url(suffix="preview-token/"))
        self.assertEqual(resp.status_code, detail)
        self.assertNotEqual(detail, 200)

    def test_anonymous_rejected(self):
        resp = self.client.get(self.url(suffix="preview-token/"))
        self.assertIn(resp.status_code, (401, 403, 404))
