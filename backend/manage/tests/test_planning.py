# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date, datetime, time
from unittest import mock

from django.core import mail
from django.utils import timezone

from events.models import Event, EventDay, TeamMember
from events.testing import make_event
from manage.tests.test_events import EventSetup, add_registration
from program import planning
from program.models import Contributor, Item, Room, Track
from program.placement import placement_key
from registrations.services import RegistrationError

DAY = date(2027, 10, 6)


def local(d, h, m=0):
    return timezone.make_aware(datetime(d.year, d.month, d.day, h, m))


class PlanningSetup(EventSetup):
    def setUp(self):
        super().setUp()
        # Fixed local day 09:00-17:30 (single day: bounds come from starts_at/ends_at).
        Event.objects.filter(pk=self.event.pk).update(
            starts_at=local(DAY, 9), ends_at=local(DAY, 17, 30)
        )
        EventDay.objects.filter(event=self.event).update(
            date=DAY, start_time=time(9), duration_minutes=510
        )
        self.event.refresh_from_db()
        self.room_a = Room.objects.create(event=self.event, name_de="Saal A", name_en="Hall A")
        self.room_b = Room.objects.create(
            event=self.event, name_de="Saal B", name_en="Hall B", position=1
        )

    def program_url(self, suffix=""):
        return self.url(suffix=f"program/{suffix}")

    def placement_url(self, item):
        return self.url(suffix=f"items/{item.pk}/placement/")

    def rooms_url(self, suffix=""):
        return self.url(suffix=f"rooms/{suffix}")

    def session(self, title="Talk", *, status="accepted", reg=None, duration=30, **kw):
        item = Item.objects.create(
            event=self.event, title_de=title, duration_minutes=duration,
            status=status, submitted_by=reg, **kw,
        )
        if reg is not None:
            Contributor.objects.create(item=item, position=0, name=reg.name, registration=reg)
        return item

    def place(self, item, *, version=None, date="2027-10-06", start_time="10:00",
              room=None, plenary=False, user=None):
        item.refresh_from_db()
        body = {
            "version": item.version if version is None else version,
            "date": date, "start_time": start_time, "room": room, "plenary": plenary,
        }
        return self.as_user(user or self.member).patch(
            self.placement_url(item), body, format="json"
        )


class PlanPayloadTests(PlanningSetup):
    def test_plan_payload_shape_and_only_accepted(self):
        track = Track.objects.create(event=self.event, name_de="T")
        reg = add_registration(self.event, self.quota, "confirmed")
        a = self.session("A", reg=reg, track=track)
        Contributor.objects.create(item=a, position=1, name="Bob", affiliation="Uni")
        self.session("B", status="submitted")
        self.session("C", status="rejected")
        pause = Item.objects.create(
            event=self.event, kind="break", title_de="Pause", duration_minutes=15,
            status="accepted", plenary=True,
        )
        resp = self.as_user(self.member).get(self.program_url())
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(
            set(body),
            {"days", "snap_minutes", "published", "rooms", "tracks", "items",
             "warnings", "pending_schedule_notifications"},
        )
        self.assertEqual(body["days"], [{"date": "2027-10-06", "start": "09:00", "end": "17:30"}])
        self.assertEqual(body["snap_minutes"], 15)
        self.assertIs(body["published"], False)
        self.assertEqual(
            body["rooms"],
            [
                {"id": self.room_a.pk, "name_de": "Saal A", "name_en": "Hall A", "position": 0},
                {"id": self.room_b.pk, "name_de": "Saal B", "name_en": "Hall B", "position": 1},
            ],
        )
        self.assertEqual(
            body["tracks"],
            [{"id": track.pk, "name_de": "T", "name_en": "", "color": "blue", "position": 0}],
        )
        self.assertEqual([i["id"] for i in body["items"]], [a.pk, pause.pk])
        first = body["items"][0]
        self.assertEqual(
            set(first),
            {"id", "kind", "title_de", "title_en", "duration_minutes", "track", "date",
             "start_time", "room", "plenary", "version", "changed_at", "contributors"},
        )
        self.assertEqual(
            first["contributors"],
            [{"name": reg.name, "affiliation": ""}, {"name": "Bob", "affiliation": "Uni"}],
        )
        self.assertEqual((first["date"], first["start_time"], first["room"]), (None, None, None))
        self.assertEqual(first["version"], 1)
        self.assertIs(body["items"][1]["plenary"], True)
        self.assertEqual(body["warnings"], [])
        self.assertEqual(body["pending_schedule_notifications"], 0)

    def test_plan_for_event_without_days(self):
        EventDay.objects.filter(event=self.event).delete()
        body = self.as_user(self.member).get(self.program_url()).json()
        self.assertEqual(body["days"], [{"date": "2027-10-06", "start": "09:00", "end": "17:30"}])

    def test_plan_for_dateless_draft_has_no_days(self):
        event = Event.objects.create(
            organizer=self.hoi, slug="ohne-termin", title="Ohne Termin",
            status=Event.Status.DRAFT,
        )
        TeamMember.objects.create(event=event, user=self.member)
        resp = self.as_user(self.member).get(self.url(event, "program/"))
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["days"], [])

    def test_warnings_in_payload(self):
        reg = add_registration(self.event, self.quota, "confirmed")
        a = self.session("A", reg=reg)
        b = self.session("B", reg=reg)
        self.place(a, room=self.room_a.pk)
        resp = self.place(b, room=self.room_b.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(
            resp.json()["warnings"],
            [{"code": "person_overlap", "items": [a.pk, b.pk], "person": reg.name}],
        )

    def test_registration_ended_warning(self):
        reg = add_registration(self.event, self.quota, "confirmed")
        a = self.session("A", reg=reg)
        self.place(a, room=self.room_a.pk)
        reg.status = "cancelled"
        reg.save(update_fields=["status"])
        body = self.as_user(self.member).get(self.program_url()).json()
        self.assertEqual(body["warnings"], [{"code": "registration_ended", "items": [a.pk]}])

    def test_get_program_has_no_side_effects(self):
        a = self.session("A")
        self.place(a, room=self.room_a.pk)
        a.refresh_from_db()
        before = (a.version, a.changed_at, a.updated_at, a.notified_placement)
        event_before = Event.objects.filter(pk=self.event.pk).values().get()
        for _ in range(2):
            self.assertEqual(self.as_user(self.member).get(self.program_url()).status_code, 200)
        a.refresh_from_db()
        self.assertEqual((a.version, a.changed_at, a.updated_at, a.notified_placement), before)
        self.assertEqual(Event.objects.filter(pk=self.event.pk).values().get(), event_before)

    def test_snap_minutes_patch(self):
        resp = self.as_user(self.member).patch(self.program_url(), {"snap_minutes": 7}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"snap_minutes": ["invalid"]}})
        for bad in ("10", True, None):
            resp = self.client.patch(self.program_url(), {"snap_minutes": bad}, format="json")
            self.assertEqual(resp.status_code, 400, bad)
        resp = self.client.patch(self.program_url(), {"snap_minutes": 10}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["snap_minutes"], 10)
        self.event.refresh_from_db()
        self.assertEqual(self.event.program_snap_minutes, 10)

    def test_outsider_gets_404(self):
        item = self.session("A")
        for user in (self.nobody, self.km_admin):
            self.as_user(user)
            self.assertEqual(self.client.get(self.program_url()).status_code, 404)
            self.assertEqual(self.client.get(self.rooms_url()).status_code, 404)
            resp = self.client.patch(self.placement_url(item), {"version": 1}, format="json")
            self.assertEqual(resp.status_code, 404)


class PlacementTests(PlanningSetup):
    def test_place_session_in_room(self):
        a = self.session("A")
        resp = self.place(a, room=self.room_a.pk, start_time="10:15")
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        entry = body["items"][0]
        self.assertEqual(entry["version"], 2)
        self.assertEqual(
            (entry["date"], entry["start_time"], entry["room"], entry["plenary"]),
            ("2027-10-06", "10:15", self.room_a.pk, False),
        )
        self.assertEqual(body["warnings"], [])
        a.refresh_from_db()
        self.assertEqual((a.date, a.start_time, a.room_id, a.version), (DAY, time(10, 15), self.room_a.pk, 2))
        self.assertIsNone(a.changed_at)  # program not published

    def test_place_plenary(self):
        a = self.session("A")
        resp = self.place(a, plenary=True)
        self.assertEqual(resp.status_code, 200, resp.content)
        a.refresh_from_db()
        self.assertTrue(a.plenary)
        self.assertIsNone(a.room_id)

    def test_place_stale_version_409(self):
        a = self.session("A")
        body = {"version": 1, "date": "2027-10-06", "start_time": "10:00",
                "room": self.room_a.pk, "plenary": False}
        resp = self.as_user(self.member).patch(self.placement_url(a), body, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        moved = {**body, "start_time": "11:00", "room": self.room_b.pk}
        for sent in (body, moved):
            resp = self.client.patch(self.placement_url(a), sent, format="json")
            self.assertEqual(resp.status_code, 409)
            self.assertEqual(resp.json(), {"code": "stale"})
        for bad in (None, "2", True):
            resp = self.client.patch(
                self.placement_url(a), {**moved, "version": bad}, format="json"
            )
            self.assertEqual(resp.status_code, 409, bad)
        a.refresh_from_db()
        self.assertEqual(
            (a.date, a.start_time, a.room_id, a.version), (DAY, time(10), self.room_a.pk, 2)
        )

    def test_item_vanishing_under_lock_is_404(self):
        a = self.session("A")
        with mock.patch(
            "program.planning.lock_item", side_effect=RegistrationError("not_found")
        ):
            resp = self.place(a, room=self.room_a.pk)
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})

    def test_place_rejects(self):
        a = self.session("A")
        pause = Item.objects.create(
            event=self.event, kind="break", title_de="Pause", duration_minutes=15,
            status="accepted", plenary=True,
        )
        foreign = Room.objects.create(event=self.km_event, name_de="F")
        cases = [
            (a, {"date": "2027-10-07", "room": self.room_a.pk}, {"date": ["not_a_day"]}),
            (a, {"start_time": "10:07", "room": self.room_a.pk}, {"start_time": ["off_grid"]}),
            (a, {"start_time": "10:00:00", "room": self.room_a.pk}, {"start_time": ["off_grid"]}),
            (a, {"start_time": "x", "room": self.room_a.pk}, {"start_time": ["off_grid"]}),
            (a, {"room": foreign.pk}, {"room": ["invalid"]}),
            (a, {"room": self.room_a.pk, "plenary": True}, {"plenary": ["room_xor_plenary"]}),
            (a, {"room": None, "plenary": False}, {"plenary": ["room_xor_plenary"]}),
            (pause, {"room": self.room_a.pk, "plenary": False}, {"plenary": ["break_is_plenary"]}),
            (a, {"room": self.room_a.pk, "plenary": 0}, {"plenary": ["invalid"]}),
            (a, {"room": None, "plenary": 1}, {"plenary": ["invalid"]}),
            (pause, {"room": None, "plenary": 1}, {"plenary": ["invalid"]}),
        ]
        for item, overrides, fields in cases:
            resp = self.place(item, **overrides)
            self.assertEqual(resp.status_code, 400, overrides)
            self.assertEqual(resp.json(), {"code": "invalid", "fields": fields}, overrides)
            item.refresh_from_db()
            self.assertEqual((item.date, item.start_time, item.room_id, item.version), (None, None, None, 1))

    def test_snap_follows_event_setting(self):
        Event.objects.filter(pk=self.event.pk).update(program_snap_minutes=5)
        a = self.session("A")
        resp = self.place(a, start_time="10:05", room=self.room_a.pk)
        self.assertEqual(resp.status_code, 200, resp.content)

    def test_outside_day_is_allowed_with_warning(self):
        a = self.session("A")
        resp = self.place(a, start_time="17:15", room=self.room_a.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["warnings"], [{"code": "outside_day", "items": [a.pk]}])

    def test_place_not_accepted_409(self):
        a = self.session("A", status="submitted")
        resp = self.place(a, room=self.room_a.pk, version=99)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "not_accepted"})
        a.refresh_from_db()
        self.assertEqual((a.date, a.version), (None, 1))

    def test_unknown_item_404(self):
        foreign = Item.objects.create(
            event=self.km_event, title_de="F", duration_minutes=30, status="accepted"
        )
        resp = self.as_user(self.member).patch(
            self.url(suffix=f"items/{foreign.pk}/placement/"), {"version": 1}, format="json"
        )
        self.assertEqual(resp.status_code, 404)

    def test_unplace_with_all_null(self):
        a = self.session("A")
        self.place(a, room=self.room_a.pk)
        resp = self.place(a, date=None, start_time=None, room=None, plenary=False)
        self.assertEqual(resp.status_code, 200, resp.content)
        a.refresh_from_db()
        self.assertEqual((a.date, a.start_time, a.room_id, a.plenary, a.version), (None, None, None, False, 3))
        pause = Item.objects.create(
            event=self.event, kind="break", title_de="Pause", duration_minutes=15,
            status="accepted", plenary=True,
        )
        self.place(pause, plenary=True)
        resp = self.place(pause, date=None, start_time=None, room=None, plenary=True)
        self.assertEqual(resp.status_code, 200, resp.content)
        pause.refresh_from_db()
        self.assertEqual((pause.date, pause.plenary, pause.version), (None, True, 3))

    def test_changed_at_only_when_published(self):
        a = self.session("A")
        self.place(a, room=self.room_a.pk)
        a.refresh_from_db()
        self.assertIsNone(a.changed_at)
        Event.objects.filter(pk=self.event.pk).update(program_published=True)
        self.place(a, room=self.room_b.pk)
        a.refresh_from_db()
        self.assertIsNotNone(a.changed_at)
        stamp = a.changed_at
        resp = self.as_user(self.member).patch(
            self.url(suffix=f"items/{a.pk}/"), {"abstract_de": "Neu"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        a.refresh_from_db()
        self.assertEqual(a.changed_at, stamp)
        resp = self.client.patch(
            self.url(suffix=f"items/{a.pk}/"), {"title_de": "Neuer Titel"}, format="json"
        )
        a.refresh_from_db()
        self.assertGreater(a.changed_at, stamp)

    def test_read_only_member_cannot_place(self):
        a = self.session("A")
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        resp = self.place(a, room=self.room_a.pk)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(self.client.get(self.program_url()).status_code, 200)
        resp = self.client.patch(self.program_url(), {"snap_minutes": 10}, format="json")
        self.assertEqual(resp.status_code, 403)
        a.refresh_from_db()
        self.assertEqual((a.date, a.version), (None, 1))


class ItemChangeTests(PlanningSetup):
    def test_item_patch_bumps_version(self):
        a = self.session("A")
        url = self.url(suffix=f"items/{a.pk}/")
        resp = self.as_user(self.member).patch(url, {"abstract_de": "x"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["version"], 2)
        resp = self.client.patch(url, {"contributors": [{"name": "Eve"}]}, format="json")
        self.assertEqual(resp.json()["version"], 3)
        a.refresh_from_db()
        self.assertEqual(a.version, 3)

    def test_item_entry_has_placement(self):
        a = self.session("A")
        self.place(a, room=self.room_a.pk)
        body = self.as_user(self.member).get(self.url(suffix="items/?status=accepted")).json()
        entry = body["items"][0]
        self.assertEqual(
            (entry["version"], entry["date"], entry["start_time"], entry["room"], entry["plenary"]),
            (2, "2027-10-06", "10:00", self.room_a.pk, False),
        )

    def test_new_break_is_plenary(self):
        resp = self.as_user(self.member).post(
            self.url(suffix="items/"),
            {"kind": "break", "title_de": "Pause", "duration_minutes": 15},
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        self.assertTrue(resp.json()["plenary"])
        resp = self.client.post(
            self.url(suffix="items/"),
            {"title_de": "Session", "duration_minutes": 30},
            format="json",
        )
        self.assertFalse(resp.json()["plenary"])

    def test_decide_back_to_submitted_unplaces(self):
        reg = add_registration(self.event, self.quota, "confirmed")
        a = self.session("A", reg=reg)
        Event.objects.filter(pk=self.event.pk).update(program_published=True)
        self.place(a, room=self.room_a.pk)
        a.refresh_from_db()
        self.assertEqual(a.version, 2)
        resp = self.as_user(self.member).post(
            self.url(suffix=f"items/{a.pk}/decide/"), {"decision": "submitted"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        a.refresh_from_db()
        self.assertEqual(a.status, "submitted")
        self.assertEqual((a.date, a.start_time, a.room_id, a.version), (None, None, None, 3))
        self.assertIsNotNone(a.changed_at)  # published program
        # A decision on an unplaced item still counts as a write.
        self.as_user(self.member).post(
            self.url(suffix=f"items/{a.pk}/decide/"), {"decision": "accepted"}, format="json"
        )
        a.refresh_from_db()
        self.assertEqual(a.version, 4)

    def test_placed_by_date_on_event(self):
        a = self.session("A")
        b = self.session("B")
        self.session("C")
        self.place(a, room=self.room_a.pk)
        self.place(b, room=self.room_b.pk)
        body = self.as_user(self.member).get(self.url()).json()
        self.assertEqual(body["placed_by_date"], {"2027-10-06": 2})
        listing = self.client.get("/api/manage/events/").json()
        mine = next(e for e in listing if e["id"] == self.event.pk)
        self.assertEqual(mine["placed_by_date"], {"2027-10-06": 2})
        # Read-only: ignored on write.
        resp = self.client.patch(self.url(), {"placed_by_date": {"2027-10-06": 0}}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["placed_by_date"], {"2027-10-06": 2})

    def test_export_has_placement_columns(self):
        a = self.session("A")
        b = self.session("B")
        c = self.session("C")
        self.place(a, room=self.room_a.pk)
        self.place(b, plenary=True, start_time="11:00")
        resp = self.as_user(self.member).get(self.url(suffix="items/export.csv"))
        lines = resp.content.decode("utf-8-sig").split("\r\n")
        self.assertEqual(
            lines[0],
            "ID;Art;Status;Titel;Track;Dauer (Min.);Tag;Beginn;Raum;"
            "Beitragende;Einreichende Person;E-Mail;Kurzfassung",
        )
        self.assertEqual(lines[1], f"{a.pk};Session;Angenommen;A;;30;2027-10-06;10:00;Saal A;;;;")
        self.assertEqual(lines[2], f"{b.pk};Session;Angenommen;B;;30;2027-10-06;11:00;Plenum;;;;")
        self.assertEqual(lines[3], f"{c.pk};Session;Angenommen;C;;30;;;;;;;")
        en = self.client.get(self.url(suffix="items/export.csv?lang=en")).content.decode("utf-8-sig")
        en_lines = en.split("\r\n")
        self.assertEqual(
            en_lines[0],
            "ID;Type;Status;Title;Track;Duration (min);Day;Start;Room;"
            "Contributors;Submitted by;Email;Abstract",
        )
        self.assertIn(";2027-10-06;10:00;Hall A;", en_lines[1])
        self.assertIn(";2027-10-06;11:00;Plenary;", en_lines[2])


class RoomApiTests(PlanningSetup):
    def test_room_crud_and_order(self):
        resp = self.as_user(self.member).post(
            self.rooms_url(), {"name_de": "Saal C", "name_en": "Hall C"}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(set(body), {"id", "name_de", "name_en", "position"})
        self.assertEqual(body["position"], 2)
        c = body["id"]
        resp = self.client.post(self.rooms_url(), {"name_en": "x"}, format="json")
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"name_de": ["required"]}})
        resp = self.client.patch(self.rooms_url(f"{c}/"), {"name_de": "Saal Z"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["name_de"], "Saal Z")
        listing = self.client.get(self.rooms_url()).json()
        self.assertEqual([r["name_de"] for r in listing], ["Saal A", "Saal B", "Saal Z"])
        resp = self.client.post(
            self.rooms_url("order/"), {"ids": [c, self.room_a.pk, self.room_b.pk]}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual([r["name_de"] for r in resp.json()], ["Saal Z", "Saal A", "Saal B"])
        resp = self.client.post(self.rooms_url("order/"), {"ids": [c]}, format="json")
        self.assertEqual(resp.status_code, 400)
        foreign = Room.objects.create(event=self.km_event, name_de="F")
        self.assertEqual(
            self.client.patch(self.rooms_url(f"{foreign.pk}/"), {"name_de": "X"}, format="json").status_code,
            404,
        )
        resp = self.client.delete(self.rooms_url(f"{c}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"unplaced": 0})
        self.assertFalse(Room.objects.filter(pk=c).exists())

    def test_room_delete_unplaces_and_reports_count(self):
        a = self.session("A")
        b = self.session("B")
        other = self.session("C")
        self.place(a, room=self.room_a.pk)
        self.place(b, room=self.room_a.pk, start_time="11:00")
        self.place(other, room=self.room_b.pk)
        resp = self.as_user(self.member).delete(self.rooms_url(f"{self.room_a.pk}/"))
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json(), {"unplaced": 2})
        for item in (a, b):
            item.refresh_from_db()
            self.assertEqual((item.date, item.start_time, item.room_id, item.version), (None, None, None, 3))
        other.refresh_from_db()
        self.assertEqual((other.room_id, other.version), (self.room_b.pk, 2))

    def test_read_only_member_cannot_write_rooms(self):
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.as_user(self.member)
        self.assertEqual(self.client.get(self.rooms_url()).status_code, 200)
        for method, suffix, body in (
            ("post", "", {"name_de": "N"}),
            ("patch", f"{self.room_a.pk}/", {"name_de": "N"}),
            ("delete", f"{self.room_a.pk}/", None),
            ("post", "order/", {"ids": [self.room_a.pk, self.room_b.pk]}),
        ):
            resp = getattr(self.client, method)(self.rooms_url(suffix), body, format="json")
            self.assertEqual(resp.status_code, 403, (method, suffix))


class SuggestApiTests(PlanningSetup):
    def suggestion_url(self):
        return self.program_url("suggestion/")

    def apply_url(self):
        return self.program_url("apply/")

    def publish_url(self):
        return self.program_url("publish/")

    def snapshot(self):
        return list(
            Item.objects.order_by("id").values_list(
                "id", "version", "date", "start_time", "room_id", "plenary", "changed_at"
            )
        )

    def test_suggestion_is_read_only(self):
        self.session("A")
        self.session("B", duration=60)
        self.session("C", status="submitted")
        Item.objects.create(
            event=self.event, kind="break", title_de="Pause", duration_minutes=15,
            status="accepted", plenary=True,
        )
        before = self.snapshot()
        resp = self.as_user(self.member).get(self.suggestion_url())
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(set(body), {"placements", "unplaced"})
        self.assertEqual(len(body["placements"]), 2)
        self.assertEqual(body["unplaced"], [])
        for entry in body["placements"]:
            self.assertEqual(set(entry), {"id", "version", "date", "start_time", "room"})
            self.assertEqual(entry["version"], 1)
        self.assertEqual(self.snapshot(), before)

    def test_suggestion_then_apply_places_all(self):
        a = self.session("A")
        b = self.session("B", duration=60)
        sugg = self.as_user(self.member).get(self.suggestion_url()).json()
        resp = self.client.post(self.apply_url(), {"placements": sugg["placements"]}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(sum(1 for i in body["items"] if i["start_time"]), 2)
        for item in (a, b):
            item.refresh_from_db()
            self.assertTrue(item.is_placed)
            self.assertFalse(item.plenary)
            self.assertEqual(item.version, 2)
        again = self.client.get(self.suggestion_url()).json()
        self.assertEqual(again, {"placements": [], "unplaced": []})

    def test_apply_stale_rolls_back_everything(self):
        a = self.session("A")
        b = self.session("B")
        sugg = self.as_user(self.member).get(self.suggestion_url()).json()
        Item.objects.filter(pk=b.pk).update(version=5)
        before = self.snapshot()
        resp = self.client.post(self.apply_url(), {"placements": sugg["placements"]}, format="json")
        self.assertEqual(resp.status_code, 409, resp.content)
        self.assertEqual(resp.json(), {"code": "stale"})
        self.assertEqual(self.snapshot(), before)
        a.refresh_from_db()
        self.assertFalse(a.is_placed)
        entry = {**sugg["placements"][0]}
        del entry["version"]
        resp = self.client.post(self.apply_url(), {"placements": [entry]}, format="json")
        self.assertEqual(resp.status_code, 409)

    def test_apply_validates_like_place(self):
        a = self.session("A")
        b = self.session("B")
        base = {"version": 1, "date": "2027-10-06", "start_time": "10:00", "room": self.room_a.pk}
        before = self.snapshot()
        bad = [
            ({**base, "id": b.pk, "start_time": "10:07"}, "start_time"),
            ({**base, "id": b.pk, "date": "2027-10-07"}, "date"),
            ({**base, "id": b.pk, "room": 99999}, "room"),
            ({**base, "id": b.pk, "room": None}, "plenary"),
        ]
        for entry, field in bad:
            resp = self.as_user(self.member).post(
                self.apply_url(),
                {"placements": [{**base, "id": a.pk}, entry]},
                format="json",
            )
            self.assertEqual(resp.status_code, 400, resp.content)
            self.assertIn(field, resp.json()["fields"], entry)
            self.assertEqual(self.snapshot(), before)
        pending = Item.objects.create(
            event=self.event, title_de="S", duration_minutes=30, status="submitted"
        )
        resp = self.client.post(
            self.apply_url(), {"placements": [{**base, "id": pending.pk}]}, format="json"
        )
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "not_accepted"})
        resp = self.client.post(
            self.apply_url(), {"placements": [{**base, "id": 99999}]}, format="json"
        )
        self.assertEqual(resp.status_code, 404)
        before = self.snapshot()
        for junk in ("x", 5, None, {"id": 1}, [3], [{**base, "id": a.pk}] * 2):
            resp = self.client.post(self.apply_url(), {"placements": junk}, format="json")
            self.assertEqual(resp.status_code, 400, junk)
        self.assertEqual(self.snapshot(), before)

    def test_apply_with_item_of_other_event_is_404(self):
        a = self.session("A")
        other_event = make_event(self.hoi, title_de="Andere")
        foreign = Item.objects.create(
            event=other_event, title_de="Fremd", duration_minutes=30, status="accepted"
        )
        base = {"version": 1, "date": "2027-10-06", "start_time": "10:00", "room": self.room_a.pk}
        before = self.snapshot()
        resp = self.as_user(self.member).post(
            self.apply_url(),
            {"placements": [{**base, "id": a.pk}, {**base, "id": foreign.pk, "start_time": "11:00"}]},
            format="json",
        )
        self.assertEqual(resp.status_code, 404, resp.content)
        self.assertEqual(self.snapshot(), before)
        a.refresh_from_db()
        foreign.refresh_from_db()
        self.assertFalse(a.is_placed)
        self.assertEqual((foreign.date, foreign.version), (None, 1))

    def test_apply_rejects_empty_list(self):
        for body in ({"placements": []}, {}, {"placements": "x"}):
            resp = self.as_user(self.member).post(self.apply_url(), body, format="json")
            self.assertEqual(resp.status_code, 400, body)
            self.assertEqual(resp.json()["code"], "invalid")

    def test_apply_sets_changed_at_when_published(self):
        a = self.session("A")
        Event.objects.filter(pk=self.event.pk).update(program_published=True)
        sugg = self.as_user(self.member).get(self.suggestion_url()).json()
        resp = self.client.post(self.apply_url(), {"placements": sugg["placements"]}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        a.refresh_from_db()
        self.assertIsNotNone(a.changed_at)

    def test_read_only_member_cannot_apply_or_publish(self):
        self.session("A")
        sugg = self.as_user(self.member).get(self.suggestion_url()).json()
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.assertEqual(self.client.get(self.suggestion_url()).status_code, 200)
        self.assertEqual(
            self.client.post(self.apply_url(), {"placements": sugg["placements"]}, format="json")
            .status_code, 403,
        )
        self.assertEqual(
            self.client.post(self.publish_url(), {"published": True}, format="json").status_code,
            403,
        )

    def test_publish_toggle_and_no_changed_at(self):
        a = self.session("A")
        self.place(a, room=self.room_a.pk)
        a.refresh_from_db()
        self.assertIsNone(a.changed_at)
        resp = self.as_user(self.member).post(
            self.publish_url(), {"published": True}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertIs(resp.json()["published"], True)
        self.event.refresh_from_db()
        self.assertTrue(self.event.program_published)
        resp = self.client.post(self.publish_url(), {"published": False}, format="json")
        self.assertIs(resp.json()["published"], False)
        a.refresh_from_db()
        self.assertIsNone(a.changed_at)
        self.assertEqual(a.version, 2)

    def test_publish_requires_bool(self):
        for body in ({}, {"published": 1}, {"published": "true"}, {"published": None}):
            resp = self.as_user(self.member).post(self.publish_url(), body, format="json")
            self.assertEqual(resp.status_code, 400, body)
            self.assertEqual(resp.json()["code"], "invalid")
        self.event.refresh_from_db()
        self.assertFalse(self.event.program_published)


class ScheduleNotifyTests(PlanningSetup):
    def notify_url(self):
        return self.program_url("notify-schedule/")

    def setUp(self):
        super().setUp()
        self.reg = add_registration(self.event, self.quota, "confirmed")

    def session(self, title="Talk", *, reg=None, **kw):
        # Submitted items count only once their decision has been communicated.
        if reg is not None:
            kw.setdefault("decision_notified_at", timezone.now())
        return super().session(title, reg=reg, **kw)

    def placed(self, title="Talk", reg=None, **kw):
        item = self.session(title, reg=reg or self.reg, **kw)
        resp = self.place(item, room=self.room_a.pk)
        self.assertEqual(resp.status_code, 200, resp.content)
        item.refresh_from_db()
        return item

    def pending(self):
        return self.as_user(self.member).get(self.program_url()).json()[
            "pending_schedule_notifications"
        ]

    def test_count_only_changed_active_submissions(self):
        counted = self.placed("Counts")
        team = self.session("Team")
        self.assertEqual(self.place(team, room=self.room_a.pk, start_time="12:00").status_code, 200)
        gone = add_registration(self.event, self.quota, "cancelled")
        ended = self.session("Ended", reg=gone)
        self.assertEqual(self.place(ended, room=self.room_b.pk).status_code, 200)
        rejected = add_registration(self.event, self.quota, "rejected")
        rej = self.session("Rejected", reg=rejected)
        self.assertEqual(self.place(rej, room=self.room_b.pk, start_time="12:00").status_code, 200)
        same = self.session("Same", reg=add_registration(self.event, self.quota, "waitlisted"))
        self.assertEqual(self.place(same, room=self.room_b.pk, start_time="14:00").status_code, 200)
        same.refresh_from_db()
        Item.objects.filter(pk=same.pk).update(notified_placement=placement_key(same))
        self.assertEqual(self.pending(), 1)
        self.assertEqual(
            [i.pk for i in planning.pending_schedule_notifications(self.event)], [counted.pk]
        )

    def test_notify_creates_timeline_and_sets_notified_placement(self):
        item = self.placed("Mein Talk", duration=45)
        version = item.version
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.as_user(self.member).post(self.notify_url())
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json(), {"sent": 1})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Saal A", mail.outbox[0].body)
        entry = self.reg.timeline.get(kind="contribution_scheduled")
        self.assertEqual(entry.actor, self.member)
        self.assertEqual(
            entry.data,
            {"item": item.pk, "title": "Mein Talk", "date": "2027-10-06", "start": "10:00",
             "end": "10:45", "room": "Saal A", "plenary": False},
        )
        item.refresh_from_db()
        self.assertEqual(item.notified_placement, placement_key(item))
        self.assertEqual(item.version, version)
        self.assertEqual(self.pending(), 0)

    def test_room_falls_back_to_other_language_and_plenary_has_no_room(self):
        self.reg.language = "en"
        self.reg.save()
        Room.objects.filter(pk=self.room_a.pk).update(name_en="")
        self.placed("A")
        self.as_user(self.member).post(self.notify_url())
        self.assertEqual(self.reg.timeline.get().data["room"], "Saal A")
        other = add_registration(self.event, self.quota, "confirmed")
        item = self.session("P", reg=other)
        self.place(item, start_time="12:00", plenary=True)
        self.as_user(self.member).post(self.notify_url())
        data = other.timeline.get(kind="contribution_scheduled").data
        self.assertEqual((data["room"], data["plenary"]), ("", True))

    def test_notify_twice_sends_nothing_second_time(self):
        self.placed()
        self.assertEqual(self.as_user(self.member).post(self.notify_url()).json(), {"sent": 1})
        self.assertEqual(self.as_user(self.member).post(self.notify_url()).json(), {"sent": 0})
        self.assertEqual(self.reg.timeline.filter(kind="contribution_scheduled").count(), 1)

    def test_moved_after_notify_counts_again(self):
        item = self.placed()
        self.as_user(self.member).post(self.notify_url())
        self.assertEqual(self.place(item, room=self.room_b.pk).status_code, 200)
        self.assertEqual(self.pending(), 1)
        self.assertEqual(self.as_user(self.member).post(self.notify_url()).json(), {"sent": 1})
        self.assertEqual(self.reg.timeline.filter(kind="contribution_scheduled").count(), 2)

    def test_requires_write_access(self):
        self.placed()
        self.assertEqual(self.as_user(self.nobody).post(self.notify_url()).status_code, 404)
        self.assertEqual(self.client.get(self.notify_url()).status_code, 405)

    def test_unplaced_by_decision_is_not_pending(self):
        # A communicated decision cannot be taken back, so the decision is still open here.
        item = self.placed(decision_notified_at=None)
        resp = self.as_user(self.member).post(
            self.url(suffix=f"items/{item.pk}/decide/"), {"decision": "submitted"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        item.refresh_from_db()
        self.assertFalse(item.is_placed)
        self.assertEqual(self.pending(), 0)
        self.assertEqual(self.as_user(self.member).post(self.notify_url()).json(), {"sent": 0})

    def test_decision_not_yet_notified_is_not_pending(self):
        item = self.placed("Fresh", decision_notified_at=None)
        self.assertTrue(item.is_placed)
        self.assertEqual(self.pending(), 0)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.as_user(self.member).post(self.notify_url())
        self.assertEqual(resp.json(), {"sent": 0})
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(self.reg.timeline.filter(kind="contribution_scheduled").exists())

        resp = self.client.post(self.url(suffix="items/notify/"), {}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json(), {"sent": 1})
        self.assertEqual(self.pending(), 1)
        self.assertEqual(self.client.post(self.notify_url()).json(), {"sent": 1})
        self.assertEqual(self.reg.timeline.filter(kind="contribution_scheduled").count(), 1)

    def test_read_only_member_cannot_notify(self):
        self.placed()
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.assertEqual(self.as_user(self.member).post(self.notify_url()).status_code, 403)
        self.assertFalse(self.reg.timeline.filter(kind="contribution_scheduled").exists())
