# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import time, timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from django.utils.timezone import localtime
from rest_framework.test import APIClient

from events.models import Event
from events.testing import make_event
from program.models import Contributor, Item, Room, Track
from program.public_program import public_program_payload
from program.visibility import is_publicly_visible, visible_items
from registrations.models import TimelineEntry

TOP_KEYS = {"event", "pages", "published", "days", "rooms", "tracks", "items"}
ITEM_KEYS = {
    "id", "kind", "title", "abstract", "date", "start", "end", "room",
    "plenary", "track", "contributors", "changed",
}  # fmt: skip


class PublicProgramTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.event = make_event(program_published=True)
        self.date = localtime(self.event.starts_at).date()
        self.room = Room.objects.create(event=self.event, name_de="Raum 1", position=1)
        self.room2 = Room.objects.create(event=self.event, name_de="Raum 2", position=2)

    def url(self, event=None, lang=None):
        url = f"/api/public/events/{(event or self.event).slug}/program/"
        return url + (f"?lang={lang}" if lang else "")

    def item(self, title="Vortrag", **kw):
        defaults = {
            "event": self.event,
            "title_de": title,
            "duration_minutes": 60,
            "status": Item.Status.ACCEPTED,
            "date": self.date,
            "start_time": time(10, 0),
            "room": self.room,
        }
        defaults.update(kw)
        return Item.objects.create(**defaults)

    def get(self, **kw):
        return self.client.get(self.url(**kw))

    def test_unknown_or_hidden_event_404(self):
        draft = make_event(status=Event.Status.DRAFT)
        locked = make_event(locked_by_admin=True)
        for url in (
            self.url(draft),
            self.url(locked),
            "/api/public/events/gibt-es-nicht/program/",
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response.json(), {"code": "not_found"})

    def test_unpublished_program_200_empty(self):
        self.item()
        self.event.program_published = False
        self.event.save()
        response = self.get()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIs(data["published"], False)
        for key in ("days", "rooms", "tracks", "items"):
            self.assertEqual(data[key], [])

    def make_cases(self):
        now = timezone.now()
        return {
            "team": self.item("Team", decided_at=None),
            "break": self.item("Pause", kind=Item.Kind.BREAK, start_time=time(11, 0)),
            "announced": self.item(
                "Mitgeteilt",
                start_time=time(12, 0),
                decided_at=now,
                decision_notified_at=now,
            ),
            "silent": self.item("Still", decided_at=now, decision_notified_at=None),
            "unplaced": self.item("Offen", date=None, start_time=None, room=None),
            "submitted": self.item("Eingereicht", status=Item.Status.SUBMITTED),
            "rejected": self.item("Abgelehnt", status=Item.Status.REJECTED),
            "withdrawn": self.item("Zurück", status=Item.Status.WITHDRAWN),
        }

    def test_only_accepted_placed_and_announced(self):
        self.make_cases()
        titles = {i["title"] for i in self.get().json()["items"]}
        self.assertEqual(titles, {"Team", "Pause", "Mitgeteilt"})

    def test_visible_items_matches_helper(self):
        cases = self.make_cases()
        visible = set(visible_items(self.event))
        for item in cases.values():
            self.assertEqual(item in visible, is_publicly_visible(item), item.title)

    def test_placed_needs_room_or_plenary(self):
        orphan = self.item("Ohne Raum", room=None, plenary=False)
        self.assertFalse(is_publicly_visible(orphan))
        self.assertNotIn(orphan, set(visible_items(self.event)))

    def test_days_in_local_time(self):
        self.item()
        (day, *_) = self.get().json()["days"]
        self.assertEqual(day["start"], localtime(self.event.starts_at).strftime("%H:%M"))
        self.assertNotEqual(day["start"], self.event.starts_at.strftime("%H:%M"))

    def test_item_keys_exact(self):
        item = self.item()
        Contributor.objects.create(item=item, name="Ada", affiliation="Uni")
        data = self.get().json()
        self.assertEqual(set(data), TOP_KEYS)
        (entry,) = data["items"]
        self.assertEqual(set(entry), ITEM_KEYS)
        self.assertEqual(
            entry["contributors"], [{"name": "Ada", "affiliation": "Uni"}]
        )
        self.assertEqual(set(entry["contributors"][0]), {"name", "affiliation"})

    def test_top_level_keys_exact(self):
        self.assertEqual(set(self.get().json()), TOP_KEYS)

    def test_language_fallback(self):
        self.item("Nur deutsch", room=None, plenary=True)
        room = Room.objects.create(event=self.event, name_en="Room only")
        self.item("Mit Raum", room=room, start_time=time(14, 0))
        en = self.get(lang="en").json()
        self.assertEqual(en["items"][0]["title"], "Nur deutsch")
        de = self.get(lang="de").json()
        self.assertIn("Room only", [r["name"] for r in de["rooms"]])

    def test_times_local_and_past_midnight(self):
        self.item("Spät", start_time=time(23, 30), duration_minutes=90)
        (entry,) = self.get().json()["items"]
        self.assertEqual(entry["start"], "23:30")
        self.assertEqual(entry["end"], "25:00")

    def test_changed_within_24h(self):
        now = timezone.now()
        self.item("a", changed_at=now - timedelta(hours=23))
        self.item("b", changed_at=now - timedelta(hours=25), start_time=time(11, 0))
        self.item("c", changed_at=None, start_time=time(12, 0))
        flags = {i["title"]: i["changed"] for i in self.get().json()["items"]}
        self.assertEqual(flags, {"a": True, "b": False, "c": False})

    def test_days_include_item_dates_outside_plan(self):
        other = self.date + timedelta(days=30)
        self.item("Außerhalb", date=other)
        days = self.get().json()["days"]
        self.assertEqual([d["date"] for d in days], sorted(d["date"] for d in days))
        extra = next(d for d in days if d["date"] == other.isoformat())
        self.assertIsNone(extra["start"])
        self.assertIsNone(extra["end"])
        planned = next(d for d in days if d["date"] == self.date.isoformat())
        self.assertIsNotNone(planned["start"])

    def test_tracks_only_used(self):
        used = Track.objects.create(event=self.event, name_de="Genutzt", color="red")
        Track.objects.create(event=self.event, name_de="Leer")
        self.item(track=used)
        tracks = self.get().json()["tracks"]
        self.assertEqual(
            tracks, [{"id": used.id, "name": "Genutzt", "color": "red"}]
        )

    def test_order_and_plenary(self):
        self.item("B2", room=self.room2)
        self.item("B1", room=self.room)
        self.item("Plenum", room=None, plenary=True)
        self.item("Früh", start_time=time(9, 0), room=self.room2)
        items = self.get().json()["items"]
        self.assertEqual([i["title"] for i in items], ["Früh", "Plenum", "B1", "B2"])
        self.assertIsNone(items[1]["room"])

    def test_cache_control_no_cache(self):
        self.assertEqual(self.get()["Cache-Control"], "no-cache")

    def test_get_does_not_write(self):
        item = self.item()
        before = (item.updated_at, TimelineEntry.objects.count())
        self.get()
        item.refresh_from_db()
        self.assertEqual((item.updated_at, TimelineEntry.objects.count()), before)

    def test_payload_function_pages_when_unpublished(self):
        self.event.program_published = False
        data = public_program_payload(self.event, "de", timezone.now())
        self.assertEqual(data["items"], [])
        self.assertEqual(data["pages"], [])

    def test_unpublished_program_still_lists_public_pages(self):
        from program.models import Page

        Page.objects.create(
            event=self.event, slug="info", title_de="Info", is_published=True
        )
        self.event.program_published = False
        self.event.save()
        data = self.get().json()
        self.assertEqual(data["pages"], [{"slug": "info", "title": "Info"}])

    def test_registration_page_payload_has_no_program_flag(self):
        from program.models import Page
        from program.test_services import make_registration

        Page.objects.create(
            event=self.event,
            slug="hotels",
            title_de="Hotels",
            is_published=True,
            visibility=Page.Visibility.REGISTERED,
        )
        self.item()
        reg = make_registration(self.event)
        response = self.client.get(
            f"/api/public/registrations/{reg.token}/pages/hotels/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIs(response.json()["program"], False)

    def test_public_event_program_flag(self):
        from program.models import Page

        Page.objects.create(
            event=self.event, slug="info", title_de="Info", is_published=True
        )
        page_url = f"/api/public/events/{self.event.slug}/pages/info/"
        event_url = f"/api/public/events/{self.event.slug}/"

        def flags():
            return (
                self.client.get(event_url).json()["program"],
                self.client.get(page_url).json()["program"],
            )

        self.event.program_published = False
        self.event.save()
        self.item()
        self.assertEqual(flags(), (False, False))
        self.event.program_published = True
        self.event.save()
        Item.objects.all().delete()
        self.assertEqual(flags(), (False, False))
        self.item()
        self.assertEqual(flags(), (True, True))
