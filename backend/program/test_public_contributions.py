# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from events.testing import make_event
from program.models import Item, Track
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
                {"name": "Ada Lovelace", "affiliation": "Uni OS"},
                {"name": "Grace Hopper", "affiliation": "Navy"},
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
