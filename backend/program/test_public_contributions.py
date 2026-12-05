# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import date, time

from django.core.cache import cache
from django.test import TestCase
from django.utils.timezone import now
from rest_framework.test import APIClient

from events.testing import make_event
from program.models import Contributor, Item, Room, Track
from program.test_services import make_registration
from registrations.engine.status import CANCELLED


class PublicContributionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.event = make_event(
            submissions_enabled=True, submission_durations=[20, 45]
        )
        self.track = Track.objects.create(event=self.event, name_de="KI")
        self.reg = make_registration(self.event)

    def base(self, reg=None):
        return f"/api/public/registrations/{(reg or self.reg).token}/"

    def data(self, **kw):
        d = {
            "title": "Mein Vortrag",
            "abstract": "Worum es geht.",
            "duration_minutes": 20,
            "track": self.track.id,
            "contributors": [{"name": "Grace Hopper", "affiliation": "Navy"}],
            "affiliation": "Uni OS",
            "consent": True,
        }
        d.update(kw)
        return d

    def post(self, **kw):
        return self.client.post(
            self.base() + "contributions/", self.data(**kw), format="json"
        )

    def test_my_registration_without_submissions_is_none(self):
        event = make_event(slug="zu")
        reg = make_registration(event)
        data = self.client.get(self.base(reg)).json()
        self.assertIsNone(data["submissions"])

    def test_my_registration_lists_own_items_without_internal_note(self):
        self.assertEqual(self.post().status_code, 201)
        Item.objects.update(internal_note="geheim")
        data = self.client.get(self.base()).json()["submissions"]
        self.assertTrue(data["open"])
        self.assertIsNone(data["reason"])
        self.assertIsNone(data["limit"])
        self.assertIsNone(data["remaining"])
        self.assertEqual(data["durations"], [20, 45])
        self.assertEqual(data["tracks"], [{"id": self.track.id, "name": "KI"}])
        (item,) = data["items"]
        self.assertEqual(item["title"], "Mein Vortrag")
        self.assertEqual(item["track"], self.track.id)
        self.assertEqual(item["status"], "submitted")
        self.assertEqual(
            item["contributors"],
            [
                {"name": "Ada Lovelace", "affiliation": "Uni OS", "own": True},
                {"name": "Grace Hopper", "affiliation": "Navy", "own": False},
            ],
        )
        self.assertTrue(item["can_edit"])
        self.assertTrue(item["can_withdraw"])
        self.assertNotIn("internal_note", item)
        self.assertNotIn("decision_notified_at", item)
        self.assertNotIn("geheim", str(data))

    def test_limit_and_remaining(self):
        self.event.submission_limit = 2
        self.event.save()
        self.post()
        data = self.client.get(self.base()).json()["submissions"]
        self.assertEqual((data["limit"], data["remaining"]), (2, 1))

    def test_post_creates_item_201(self):
        r = self.post()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(len(r.json()["submissions"]["items"]), 1)
        self.assertEqual(Item.objects.count(), 1)

    def test_patch_updates_item(self):
        self.post()
        item = Item.objects.get()
        r = self.client.patch(
            self.base() + f"contributions/{item.id}/",
            self.data(title="Neu"),
            format="json",
        )
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["submissions"]["items"][0]["title"], "Neu")

    def test_invalid_returns_fields_400(self):
        r = self.post(title="")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(
            r.json(), {"code": "invalid", "fields": {"title": ["required"]}}
        )

    def test_closed_returns_409_code(self):
        self.event.submissions_enabled = False
        self.event.save()
        r = self.post()
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json(), {"code": "submissions_closed"})

    def test_foreign_token_cannot_patch_or_withdraw_other_item_404(self):
        self.post()
        item = Item.objects.get()
        other = make_registration(self.event)
        url = self.base(other) + f"contributions/{item.id}/"
        r = self.client.patch(url, self.data(), format="json")
        self.assertEqual((r.status_code, r.json()), (404, {"code": "not_found"}))
        r = self.client.post(url + "withdraw/", {}, format="json")
        self.assertEqual((r.status_code, r.json()), (404, {"code": "not_found"}))
        item.refresh_from_db()
        self.assertEqual(item.status, Item.Status.SUBMITTED)

    def test_withdraw_200(self):
        self.post()
        item = Item.objects.get()
        r = self.client.post(
            self.base() + f"contributions/{item.id}/withdraw/", {}, format="json"
        )
        self.assertEqual(r.status_code, 200)
        listed = r.json()["submissions"]["items"][0]
        self.assertEqual(listed["status"], "withdrawn")
        self.assertFalse(listed["can_withdraw"])
        self.assertFalse(listed["can_edit"])

    def test_cancelled_registration_cannot_withdraw_flag(self):
        self.post()
        self.reg.status = CANCELLED
        self.reg.save()
        item = self.client.get(self.base()).json()["submissions"]["items"][0]
        self.assertFalse(item["can_withdraw"])
        self.assertFalse(item["can_edit"])

    def test_language_fallback_for_texts(self):
        self.post()
        item = self.client.get(self.base() + "?lang=en").json()["submissions"][
            "items"
        ][0]
        self.assertEqual(item["title"], "Mein Vortrag")

    def test_get_does_not_change_state(self):
        self.post()
        before = list(Item.objects.values())
        for _ in range(2):
            self.client.get(self.base())
            self.client.get(self.base() + "contributions/")
        self.assertEqual(list(Item.objects.values()), before)

    def items(self, reg=None, query=""):
        return self.client.get(self.base(reg) + query).json()["submissions"]["items"]

    def test_silent_decision_still_shows_submitted_without_actions(self):
        self.post()
        for status in (Item.Status.ACCEPTED, Item.Status.REJECTED):
            with self.subTest(status=status):
                Item.objects.update(status=status, decided_at=now())
                (item,) = self.items()
                self.assertEqual(item["status"], "submitted")
                self.assertFalse(item["can_edit"])
                self.assertFalse(item["can_withdraw"])

    def test_notified_decision_shows_real_status(self):
        self.post()
        for status in (Item.Status.ACCEPTED, Item.Status.REJECTED):
            with self.subTest(status=status):
                Item.objects.update(
                    status=status, decided_at=now(), decision_notified_at=now()
                )
                (item,) = self.items()
                self.assertEqual(item["status"], status)
                self.assertFalse(item["can_edit"])
                self.assertFalse(item["can_withdraw"])

    def test_edit_after_team_removed_own_row_keeps_other_contributors(self):
        self.post(
            contributors=[
                {"name": "Grace Hopper", "affiliation": "Navy"},
                {"name": "Alan Turing", "affiliation": "NPL"},
            ]
        )
        item = Item.objects.get()
        # The team drops the submitter's own row; the others stay.
        item.contributors.filter(registration=self.reg).delete()
        (listed,) = self.items()
        self.assertFalse(any(c["own"] for c in listed["contributors"]))
        # Build the body like the form does: own row = affiliation, others as rows.
        own = [c for c in listed["contributors"] if c["own"]]
        body = self.data(
            title=listed["title"],
            affiliation=own[0]["affiliation"] if own else "",
            contributors=[
                {"name": c["name"], "affiliation": c["affiliation"]}
                for c in listed["contributors"]
                if not c["own"]
            ],
        )
        r = self.client.patch(
            self.base() + f"contributions/{item.id}/", body, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)
        rows = list(
            item.contributors.values_list("position", "name", "registration_id")
        )
        self.assertEqual(
            rows,
            [
                (0, "Ada Lovelace", self.reg.id),
                (1, "Grace Hopper", None),
                (2, "Alan Turing", None),
            ],
        )

    def test_own_row_found_by_registration_not_position(self):
        self.post()
        item = Item.objects.get()
        # The team reorders: the submitter is no longer first.
        Contributor.objects.filter(item=item, registration=self.reg).update(position=5)
        listed = self.items()[0]["contributors"]
        self.assertEqual(
            [(c["name"], c["own"]) for c in listed],
            [("Grace Hopper", False), ("Ada Lovelace", True)],
        )

    def test_edit_keeps_position_of_own_row_after_team_reorder(self):
        self.post(
            contributors=[
                {"name": "Grace Hopper", "affiliation": "Navy"},
                {"name": "Alan Turing", "affiliation": "NPL"},
            ]
        )
        item = Item.objects.get()
        # The team puts the submitter second.
        for position, name in enumerate(["Grace Hopper", "Ada Lovelace", "Alan Turing"]):
            item.contributors.filter(name=name).update(position=position)
        listed = self.items()[0]["contributors"]
        body = self.data(
            affiliation="HOI",
            contributors=[
                {"name": c["name"], "affiliation": c["affiliation"]}
                for c in listed
                if not c["own"]
            ],
        )
        r = self.client.patch(
            self.base() + f"contributions/{item.id}/", body, format="json"
        )
        self.assertEqual(r.status_code, 200, r.content)
        rows = list(
            item.contributors.values_list("name", "affiliation", "registration_id")
        )
        self.assertEqual(
            rows,
            [
                ("Grace Hopper", "Navy", None),
                ("Ada Lovelace", "HOI", self.reg.id),
                ("Alan Turing", "NPL", None),
            ],
        )

    def test_texts_in_registration_language_not_request_language(self):
        reg = make_registration(self.event, language="en")
        r = self.client.post(
            self.base(reg) + "contributions/",
            self.data(title="My talk", abstract="About"),
            format="json",
        )
        self.assertEqual(r.status_code, 201)
        # The team adds a German translation; the participant still sees their own.
        Item.objects.update(title_de="Mein Vortrag", abstract_de="Worum")
        (item,) = self.items(reg, "?lang=de")
        self.assertEqual((item["title"], item["abstract"]), ("My talk", "About"))
        # An empty own column falls back to the other language.
        Item.objects.update(title_en="", abstract_en="")
        (item,) = self.items(reg, "?lang=en")
        self.assertEqual((item["title"], item["abstract"]), ("Mein Vortrag", "Worum"))

    def placed(self, room_name="Raum 1", plenary=False, notified=True, **room_kw):
        self.assertEqual(self.post().status_code, 201)
        room = None
        if not plenary:
            room = Room.objects.create(
                event=self.event, **({"name_de": room_name} | room_kw)
            )
        Item.objects.update(
            status=Item.Status.ACCEPTED,
            decided_at=now(),
            decision_notified_at=now() if notified else None,
            date=date(2027, 10, 5),
            start_time=time(23, 30),
            plenary=plenary,
            room=room,
            duration_minutes=45,
        )
        self.event.program_published = True
        self.event.save()

    def placement(self):
        (item,) = self.items()
        return item["placement"]

    def test_placement_shown_when_published_and_announced(self):
        self.placed()
        self.assertEqual(
            self.placement(),
            {
                "date": "2027-10-05",
                "start": "23:30",
                "end": "24:15",
                "room": "Raum 1",
                "plenary": False,
            },
        )

    def test_placement_none_when_not_placed(self):
        self.assertEqual(self.post().status_code, 201)
        self.assertIsNone(self.placement())

    def test_placement_hidden_unpublished(self):
        self.placed()
        self.event.program_published = False
        self.event.save()
        self.assertIsNone(self.placement())

    def test_placement_hidden_when_event_locked(self):
        self.placed()
        self.event.locked_by_admin = True
        self.event.save()
        self.assertIsNone(self.placement())

    def test_placement_hidden_until_decision_notified(self):
        self.placed(notified=False)
        (item,) = self.items()
        self.assertIsNone(item["placement"])
        self.assertEqual(item["status"], "submitted")

    def test_placement_plenary_room_none(self):
        self.placed(plenary=True)
        p = self.placement()
        self.assertIsNone(p["room"])
        self.assertTrue(p["plenary"])

    def test_placement_room_language_fallback(self):
        self.placed(room_name="Nur Deutsch")
        self.reg.language = "en"
        self.reg.save()
        self.assertEqual(self.placement()["room"], "Nur Deutsch")
