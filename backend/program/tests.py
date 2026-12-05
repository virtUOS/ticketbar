# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date, time

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils.timezone import now
from rest_framework.test import APIClient

from accounts.testing import make_user
from events import schedule
from events.models import Event
from events.testing import make_event
from program.models import Contributor, Item, Page, Room, Track
from program.placement import change_snapshot, mark_changed, placement_key
from registrations import retention, services
from registrations.engine.status import CANCELLED, CONFIRMED, WAITLISTED
from registrations.models import Registration, TimelineEntry


class PageModelTests(TestCase):
    def test_body_is_sanitised_in_both_languages(self):
        page = Page.objects.create(
            event=make_event(),
            slug="anfahrt",
            title_de="Anfahrt",
            body_de='<p onclick="x()">Hi</p><script>bad()</script>',
            body_en="<script>bad()</script><p>Hi</p>",
        )
        page.refresh_from_db()
        self.assertNotIn("script", page.body_de)
        self.assertNotIn("onclick", page.body_de)
        self.assertNotIn("script", page.body_en)
        self.assertIn("<p>Hi</p>", page.body_en)

    def test_reserved_slug_rejected(self):
        for slug in ("program", "register", "contributions"):
            with self.assertRaises(ValidationError) as ctx:
                Page(event=make_event(), slug=slug, title_de="x").full_clean()
            self.assertEqual(ctx.exception.error_dict["slug"][0].code, "slug_reserved")

    def test_slug_unique_per_event_only(self):
        a, b = make_event(), make_event()
        Page.objects.create(event=a, slug="hotels", title_de="Hotels")
        Page.objects.create(event=b, slug="hotels", title_de="Hotels")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Page.objects.create(event=a, slug="hotels", title_de="Hotels 2")

    def test_defaults(self):
        page = Page.objects.create(event=make_event(), slug="x", title_de="X")
        self.assertEqual(page.visibility, Page.Visibility.PUBLIC)
        self.assertFalse(page.is_published)


@override_settings(
    TICKETBAR_THROTTLE_WRITE="1000/hour", TICKETBAR_THROTTLE_READ="1000/hour"
)
class PublicPageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.event = make_event(slug="konferenz")

    def page(self, slug="anfahrt", **kw):
        kw.setdefault("title_de", slug.title())
        kw.setdefault("body_de", f"<p>{slug}</p>")
        kw.setdefault("is_published", True)
        return Page.objects.create(event=self.event, slug=slug, **kw)

    def registration(self, status=CONFIRMED, verified=True, event=None):
        event = event or self.event
        return Registration.objects.create(
            event=event,
            quota=event.quotas.get(),
            name="A",
            email="a@x.de",
            language="de",
            status=status,
            email_verified_at=now() if verified else None,
        )

    def public_url(self, page="anfahrt", slug="konferenz", lang=None):
        return f"/api/public/events/{slug}/pages/{page}/" + (
            f"?lang={lang}" if lang else ""
        )

    def token_url(self, reg, page="hotels"):
        return f"/api/public/registrations/{reg.token}/pages/{page}/"

    def assert_not_found(self, response):
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json(), {"code": "not_found"})

    def test_public_event_lists_only_published_public_pages(self):
        self.page("b-zweite", position=2, title_de="Zweite")
        self.page("a-erste", position=1, title_de="Erste")
        self.page("entwurf", is_published=False)
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        data = self.client.get("/api/public/events/konferenz/").json()
        self.assertEqual(
            data["pages"],
            [
                {"slug": "a-erste", "title": "Erste"},
                {"slug": "b-zweite", "title": "Zweite"},
            ],
        )

    def test_public_page_ok(self):
        self.page("anfahrt", title_de="Anfahrt", body_de="<p>Mit dem Zug</p>")
        self.page("parken", position=5, title_de="Parken")
        r = self.client.get(self.public_url())
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["slug"], "anfahrt")
        self.assertEqual(data["title"], "Anfahrt")
        self.assertEqual(data["body"], "<p>Mit dem Zug</p>")
        self.assertEqual(
            data["event"], {"slug": "konferenz", "title": self.event.title}
        )
        self.assertEqual([p["slug"] for p in data["pages"]], ["anfahrt", "parken"])

    def test_unpublished_page_404(self):
        self.page("anfahrt", is_published=False)
        self.assert_not_found(self.client.get(self.public_url()))

    def test_unknown_page_404(self):
        self.assert_not_found(self.client.get(self.public_url("nix")))

    def test_registered_page_via_public_url_404(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        self.assert_not_found(self.client.get(self.public_url("hotels")))

    def test_page_of_draft_event_404(self):
        draft = make_event(slug="entwurf", status=Event.Status.DRAFT)
        Page.objects.create(
            event=draft, slug="anfahrt", title_de="A", is_published=True
        )
        self.assert_not_found(self.client.get(self.public_url(slug="entwurf")))

    def test_page_of_locked_event_404(self):
        self.page("anfahrt")
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.assert_not_found(self.client.get(self.public_url()))

    def test_english_falls_back_to_german(self):
        self.page("anfahrt", title_de="Anfahrt", body_de="<p>de</p>", body_en="")
        data = self.client.get(self.public_url(lang="en")).json()
        self.assertEqual(data["body"], "<p>de</p>")
        self.assertEqual(data["title"], "Anfahrt")

    def test_english_content_used_when_present(self):
        self.page("anfahrt", title_en="Directions", body_en="<p>en</p>")
        data = self.client.get(self.public_url(lang="en")).json()
        self.assertEqual(data["title"], "Directions")
        self.assertEqual(data["body"], "<p>en</p>")

    def test_confirmed_registration_sees_registered_pages(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        self.page("anfahrt")
        self.page("intern-entwurf", visibility=Page.Visibility.REGISTERED,
                  is_published=False)
        reg = self.registration()
        mine = self.client.get(f"/api/public/registrations/{reg.token}/").json()
        self.assertEqual([p["slug"] for p in mine["pages"]], ["hotels"])
        r = self.client.get(self.token_url(reg))
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["slug"], "hotels")
        self.assertEqual(data["event"]["slug"], "konferenz")
        self.assertEqual([p["slug"] for p in data["pages"]], ["hotels"])
        self.assert_not_found(self.client.get(self.token_url(reg, "intern-entwurf")))

    def test_token_url_does_not_serve_public_pages(self):
        self.page("anfahrt")
        reg = self.registration()
        self.assert_not_found(self.client.get(self.token_url(reg, "anfahrt")))

    def test_waitlisted_registration_gets_404(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration(status=WAITLISTED)
        self.assert_not_found(self.client.get(self.token_url(reg)))
        mine = self.client.get(f"/api/public/registrations/{reg.token}/").json()
        self.assertEqual(mine["pages"], [])

    def test_unverified_registration_gets_404(self):
        Event.objects.filter(pk=self.event.pk).update(require_email_verification=True)
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration(verified=False)
        self.assert_not_found(self.client.get(self.token_url(reg)))
        mine = self.client.get(f"/api/public/registrations/{reg.token}/").json()
        self.assertEqual(mine["pages"], [])

    def test_unverified_ok_when_event_does_not_require_verification(self):
        Event.objects.filter(pk=self.event.pk).update(require_email_verification=False)
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration(verified=False)
        self.assertEqual(self.client.get(self.token_url(reg)).status_code, 200)

    def test_locked_or_non_public_event_hides_registered_pages(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration()
        for fields in (
            {"locked_by_admin": True},
            {"status": Event.Status.DRAFT},
            {"status": Event.Status.CANCELLED},
            {"status": Event.Status.ENDED},
        ):
            with self.subTest(fields=fields):
                Event.objects.filter(pk=self.event.pk).update(**fields)
                self.assert_not_found(self.client.get(self.token_url(reg)))
                mine = self.client.get(
                    f"/api/public/registrations/{reg.token}/"
                ).json()
                self.assertEqual(mine["pages"], [])
                Event.objects.filter(pk=self.event.pk).update(
                    locked_by_admin=False, status=Event.Status.PUBLISHED
                )
        self.assertEqual(self.client.get(self.token_url(reg)).status_code, 200)

    def test_paused_event_still_serves_registered_pages(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration()
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.PAUSED)
        self.assertEqual(self.client.get(self.token_url(reg)).status_code, 200)

    def test_cancelled_registration_gets_404(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        reg = self.registration(status=CANCELLED)
        self.assert_not_found(self.client.get(self.token_url(reg)))

    def test_unknown_token_404(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        self.assert_not_found(
            self.client.get("/api/public/registrations/nope/pages/hotels/")
        )

    def test_token_of_other_event_does_not_see_pages(self):
        self.page("hotels", visibility=Page.Visibility.REGISTERED)
        other = make_event(slug="andere")
        reg = self.registration(event=other)
        self.assert_not_found(self.client.get(self.token_url(reg)))

    def test_get_does_not_change_state(self):
        page = self.page("hotels", visibility=Page.Visibility.REGISTERED)
        self.page("anfahrt")
        reg = self.registration()
        before = (TimelineEntry.objects.count(), Page.objects.get(pk=page.pk).updated_at)
        self.client.get(self.token_url(reg))
        self.client.get(self.public_url())
        self.client.get(f"/api/public/registrations/{reg.token}/")
        after = (TimelineEntry.objects.count(), Page.objects.get(pk=page.pk).updated_at)
        self.assertEqual(before, after)


class ProgramModelTests(TestCase):
    def setUp(self):
        self.event = make_event()

    def test_item_defaults_accepted_session(self):
        item = Item.objects.create(event=self.event, title="Talk", duration_minutes=20)
        self.assertEqual(item.kind, Item.Kind.SESSION)
        self.assertEqual(item.status, Item.Status.ACCEPTED)
        self.assertIsNone(item.submitted_by)

    def test_registration_delete_keeps_item_and_contributor(self):
        reg = Registration.objects.create(
            event=self.event,
            quota=self.event.quotas.get(),
            name="A",
            email="a@x.de",
            language="de",
            status=CONFIRMED,
        )
        item = Item.objects.create(
            event=self.event,
            title="Talk",
            duration_minutes=20,
            status=Item.Status.SUBMITTED,
            submitted_by=reg,
        )
        contrib = Contributor.objects.create(item=item, name="A", registration=reg)
        reg.delete()
        item.refresh_from_db()
        contrib.refresh_from_db()
        self.assertIsNone(item.submitted_by)
        self.assertIsNone(contrib.registration)

    def test_track_delete_clears_item_track(self):
        track = Track.objects.create(event=self.event, name="T", position=1)
        self.assertEqual(track.color, "blue")
        item = Item.objects.create(
            event=self.event, title="Talk", duration_minutes=20, track=track
        )
        track.delete()
        item.refresh_from_db()
        self.assertIsNone(item.track)

    def test_event_submission_defaults(self):
        self.assertFalse(self.event.submissions_enabled)
        self.assertEqual(self.event.submission_durations, [])
        self.assertIsNone(self.event.submission_limit)
        self.assertIsNone(self.event.submissions_open_at)
        self.assertIsNone(self.event.submissions_close_at)


def _days(*dates):
    return [
        {"date": date.fromisoformat(d), "start_time": time(9, 0), "duration_minutes": 480}
        for d in dates
    ]


class PlacementModelTests(TestCase):
    def setUp(self):
        self.event = make_event()
        self.room = Room.objects.create(event=self.event, name="Raum A")

    def _item(self, **kw):
        kw.setdefault("title", "Talk")
        kw.setdefault("duration_minutes", 45)
        return Item.objects.create(event=self.event, **kw)

    def _set_days(self, days):
        with transaction.atomic():
            ev = Event.objects.select_for_update().get(pk=self.event.pk)
            schedule.set_days(ev, days)

    def test_item_placement_defaults(self):
        item = self._item()
        self.assertEqual(
            (item.date, item.start_time, item.room, item.plenary, item.changed_at,
             item.version, item.notified_placement),
            (None, None, None, False, None, 1, None),
        )
        self.assertFalse(item.is_placed)

    def test_is_placed_requires_room_or_plenary(self):
        item = self._item(date=date(2027, 10, 6), start_time=time(9, 30))
        self.assertFalse(item.is_placed)
        item.room = self.room
        self.assertTrue(item.is_placed)
        item.room = None
        item.plenary = True
        self.assertTrue(item.is_placed)
        item.start_time = None
        self.assertFalse(item.is_placed)

    def test_placement_key_shape(self):
        item = self._item(date=date(2027, 10, 6), start_time=time(9, 30), room=self.room)
        self.assertEqual(
            placement_key(item),
            {"date": "2027-10-06", "start": "09:30", "room": self.room.pk,
             "plenary": False, "duration": 45},
        )
        self.assertIsNone(placement_key(self._item()))

    def test_mark_changed_only_when_published_and_relevant(self):
        stamp = now()
        item = self._item(
            title_de="Alt", date=date(2027, 10, 6), start_time=time(9, 30), room=self.room
        )
        before = change_snapshot(item)
        item.title_de = "Neu"
        mark_changed(item, before, published=False, now=stamp)
        self.assertIsNone(item.changed_at)
        item.title_de = "Alt"
        item.abstract = "Kurzfassung"
        mark_changed(item, before, published=True, now=stamp)
        self.assertIsNone(item.changed_at)
        item.title_de = "Neu"
        mark_changed(item, before, published=True, now=stamp)
        self.assertEqual(item.changed_at, stamp)
        # An unplaced item that stays unplaced is not a program change.
        loose = self._item(title_de="Lose")
        before = change_snapshot(loose)
        loose.title_de = "Lose 2"
        mark_changed(loose, before, published=True, now=stamp)
        self.assertIsNone(loose.changed_at)

    def test_room_delete_keeps_item(self):
        item = self._item(date=date(2027, 10, 6), start_time=time(9, 30), room=self.room)
        self.room.delete()
        item.refresh_from_db()
        self.assertIsNone(item.room)
        self.assertEqual(item.date, date(2027, 10, 6))

    def test_set_days_time_change_keeps_placement(self):
        self._set_days(_days("2027-10-06", "2027-10-07"))
        item = self._item(date=date(2027, 10, 6), start_time=time(9, 30), room=self.room)
        days = _days("2027-10-06", "2027-10-07")
        days[0]["start_time"] = time(10, 0)
        self._set_days(days)
        item.refresh_from_db()
        self.assertEqual(item.date, date(2027, 10, 6))
        self.assertEqual(item.room, self.room)
        self.assertEqual(item.version, 1)

    def test_set_days_removed_date_unplaces(self):
        self._set_days(_days("2027-10-06", "2027-10-07"))
        kept = self._item(date=date(2027, 10, 6), start_time=time(9, 30), room=self.room)
        gone = self._item(date=date(2027, 10, 7), start_time=time(9, 30), room=self.room)
        pause = self._item(
            kind=Item.Kind.BREAK, plenary=True, date=date(2027, 10, 7), start_time=time(12, 0)
        )
        self._set_days(_days("2027-10-06"))
        gone.refresh_from_db()
        kept.refresh_from_db()
        pause.refresh_from_db()
        self.assertEqual((gone.date, gone.start_time, gone.room, gone.version), (None, None, None, 2))
        self.assertIsNone(gone.changed_at)
        self.assertEqual((pause.date, pause.plenary, pause.version), (None, True, 2))
        self.assertEqual((kept.date, kept.room, kept.version), (date(2027, 10, 6), self.room, 1))

    def test_set_days_removed_date_marks_changed_when_published(self):
        self._set_days(_days("2027-10-06", "2027-10-07"))
        Event.objects.filter(pk=self.event.pk).update(program_published=True)
        self.event.refresh_from_db()
        gone = self._item(date=date(2027, 10, 7), start_time=time(9, 30), room=self.room)
        self._set_days(_days("2027-10-06"))
        gone.refresh_from_db()
        self.assertIsNotNone(gone.changed_at)

    def test_copy_event_copies_rooms_and_snap_not_published(self):
        Room.objects.create(event=self.event, name_de="Saal", name_en="Hall", position=3)
        Event.objects.filter(pk=self.event.pk).update(
            program_snap_minutes=10, program_published=True
        )
        self.event.refresh_from_db()
        copy = services.copy_event(self.event, actor=make_user())
        self.assertEqual(copy.program_snap_minutes, 10)
        self.assertFalse(copy.program_published)
        rooms = list(copy.rooms.all())
        self.assertEqual(len(rooms), 2)
        hall = [r for r in rooms if r.position == 3][0]
        self.assertEqual((hall.name_de, hall.name_en), ("Saal", "Hall"))
        self.assertEqual(self.event.rooms.count(), 2)

    def test_purge_clears_notified_placement(self):
        item = self._item(notified_placement={"date": "2027-10-06"})
        retention.purge_event(self.event, now=now())
        item.refresh_from_db()
        self.assertIsNone(item.notified_placement)

    def test_event_program_defaults(self):
        self.assertEqual(self.event.program_snap_minutes, 15)
        self.assertFalse(self.event.program_published)
