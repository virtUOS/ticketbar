# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.utils import timezone

from events.models import Event
from manage.tests.test_events import EventSetup
from program.models import Item, Track


class TrackApiTests(EventSetup):
    def tracks_url(self, suffix=""):
        return self.url(suffix=f"tracks/{suffix}")

    def make_track(self, name, **kw):
        return Track.objects.create(event=self.event, name_de=name, **kw)

    def test_create_and_list(self):
        resp = self.as_user(self.member).post(
            self.tracks_url(), {"name_de": "Technik", "name_en": "Tech", "color": "green"}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual(set(body), {"id", "name_de", "name_en", "color", "position"})
        self.assertEqual((body["name_de"], body["name_en"], body["color"], body["position"]), ("Technik", "Tech", "green", 0))
        second = self.as_user(self.member).post(self.tracks_url(), {"name_de": "Recht"}, format="json")
        self.assertEqual(second.json()["position"], 1)
        listing = self.as_user(self.member).get(self.tracks_url()).json()
        self.assertEqual([t["name_de"] for t in listing], ["Technik", "Recht"])

    def test_name_de_required(self):
        resp = self.as_user(self.member).post(self.tracks_url(), {"name_en": "x"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"name_de": ["required"]}})

    def test_unknown_color_rejected(self):
        resp = self.as_user(self.member).post(
            self.tracks_url(), {"name_de": "A", "color": "magenta"}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"color": ["invalid"]}})
        self.assertFalse(Track.objects.exists())

    def test_patch_and_delete(self):
        track = self.make_track("A")
        resp = self.as_user(self.member).patch(
            self.tracks_url(f"{track.pk}/"), {"name_de": "B", "color": "pink"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual((resp.json()["name_de"], resp.json()["color"]), ("B", "pink"))
        item = Item.objects.create(
            event=self.event, title="T", duration_minutes=30, track=track, status="accepted"
        )
        resp = self.as_user(self.member).delete(self.tracks_url(f"{track.pk}/"))
        self.assertEqual(resp.status_code, 204)
        item.refresh_from_db()
        self.assertIsNone(item.track)

    def test_order(self):
        a, b, c = (self.make_track(n, position=i) for i, n in enumerate("ABC"))
        resp = self.as_user(self.member).post(
            self.tracks_url("order/"), {"ids": [c.pk, a.pk, b.pk]}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual([t["name_de"] for t in resp.json()], ["C", "A", "B"])
        foreign = Track.objects.create(event=self.km_event, name_de="F")
        for ids in ([a.pk], [a.pk, a.pk], [a.pk, b.pk, c.pk, foreign.pk], "x", [True]):
            resp = self.as_user(self.member).post(self.tracks_url("order/"), {"ids": ids}, format="json")
            self.assertEqual(resp.status_code, 400, ids)
            self.assertEqual(resp.json()["code"], "invalid")

    def test_outsider_gets_404(self):
        track = self.make_track("A")
        for user in (self.nobody, self.km_admin):
            self.as_user(user)
            for method, suffix in (
                ("get", ""), ("post", ""), ("post", "order/"),
                ("patch", f"{track.pk}/"), ("delete", f"{track.pk}/"),
            ):
                resp = getattr(self.client, method)(self.tracks_url(suffix), {}, format="json")
                self.assertEqual(resp.status_code, 404, (user, method, suffix))

    def test_foreign_track_id_is_404(self):
        foreign = Track.objects.create(event=self.km_event, name_de="F")
        resp = self.as_user(self.member).patch(
            self.tracks_url(f"{foreign.pk}/"), {"name_de": "X"}, format="json"
        )
        self.assertEqual(resp.status_code, 404)

    def test_read_only_member_cannot_write(self):
        track = self.make_track("A")
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.as_user(self.member)
        self.assertEqual(self.client.get(self.tracks_url()).status_code, 200)
        for method, suffix, body in (
            ("post", "", {"name_de": "N"}),
            ("patch", f"{track.pk}/", {"name_de": "N"}),
            ("delete", f"{track.pk}/", None),
            ("post", "order/", {"ids": [track.pk]}),
        ):
            resp = getattr(self.client, method)(self.tracks_url(suffix), body, format="json")
            self.assertEqual(resp.status_code, 403, (method, suffix))
            self.assertEqual(resp.json(), {"code": "event_locked"})


class SubmissionSettingsTests(EventSetup):
    def patch(self, data):
        return self.as_user(self.member).patch(self.url(), data, format="json")

    def test_set_and_read_settings(self):
        opens = timezone.now() + timedelta(days=1)
        closes = opens + timedelta(days=10)
        resp = self.patch({
            "submissions_enabled": True,
            "submissions_open_at": opens.isoformat(),
            "submissions_close_at": closes.isoformat(),
            "submission_durations": [45, 20, 20 + 40],
            "submission_limit": 3,
            "submission_hint_de": "Bitte kurz fassen",
            "submission_hint_en": "Keep it short",
        })
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertTrue(body["submissions_enabled"])
        self.assertEqual(body["submission_durations"], [20, 45, 60])
        self.assertEqual(body["submission_limit"], 3)
        self.assertEqual((body["submission_hint_de"], body["submission_hint_en"]), ("Bitte kurz fassen", "Keep it short"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.submission_durations, [20, 45, 60])
        resp = self.patch({"submission_limit": None})
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertIsNone(resp.json()["submission_limit"])

    def test_defaults_in_response(self):
        body = self.as_user(self.member).get(self.url()).json()
        self.assertEqual(
            (body["submissions_enabled"], body["submission_durations"], body["submission_limit"]),
            (False, [], None),
        )

    def test_invalid_durations(self):
        bad = ([4], [481], ["30"], [30.5], [True], [30, 30], list(range(5, 16)), "30", [])
        for durations in bad:
            resp = self.patch({"submission_durations": durations, "submissions_enabled": False})
            if durations == []:
                self.assertEqual(resp.status_code, 200, durations)
                continue
            self.assertEqual(resp.status_code, 400, durations)
            self.assertEqual(
                resp.json(), {"code": "invalid", "fields": {"submission_durations": ["invalid"]}}, durations
            )

    def test_enabled_needs_a_duration(self):
        resp = self.patch({"submissions_enabled": True})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"submission_durations": ["required"]}})
        self.assertEqual(self.patch({"submissions_enabled": True, "submission_durations": []}).status_code, 400)
        self.assertEqual(self.patch({"submissions_enabled": True, "submission_durations": [30]}).status_code, 200)
        # Emptying the durations while enabled is refused as well.
        resp = self.patch({"submission_durations": []})
        self.assertEqual(resp.json()["fields"], {"submission_durations": ["required"]})

    def test_window_reversed(self):
        now = timezone.now()
        resp = self.patch({
            "submissions_open_at": (now + timedelta(days=2)).isoformat(),
            "submissions_close_at": (now + timedelta(days=1)).isoformat(),
        })
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"submissions_close_at": ["invalid"]}})
        # One bound alone is compared with the stored one.
        Event.objects.filter(pk=self.event.pk).update(submissions_open_at=now + timedelta(days=5))
        resp = self.patch({"submissions_close_at": (now + timedelta(days=1)).isoformat()})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.patch({"submissions_open_at": None}).status_code, 200)

    def test_limit_must_be_positive(self):
        for value in (0, -1, "x"):
            resp = self.patch({"submission_limit": value})
            self.assertEqual(resp.status_code, 400, value)
            self.assertEqual(list(resp.json()["fields"]), ["submission_limit"])
            self.assertEqual(resp.json()["code"], "invalid")

    def test_copy_event_copies_tracks_and_submission_settings_not_items(self):
        opens = timezone.now() + timedelta(days=1)
        Event.objects.filter(pk=self.event.pk).update(
            submissions_enabled=True, submissions_open_at=opens, submission_durations=[20, 45],
            submission_limit=2, submission_hint_de="Hinweis", submission_hint_en="Hint",
        )
        track = Track.objects.create(event=self.event, name_de="Technik", name_en="Tech", color="teal", position=4)
        Item.objects.create(event=self.event, title="T", duration_minutes=20, track=track, status="accepted")
        resp = self.as_user(self.hoi_admin).post(self.url(suffix="copy/"), format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        copy = Event.objects.get(pk=resp.json()["id"])
        self.assertEqual(
            (copy.submissions_enabled, copy.submissions_open_at, copy.submissions_close_at,
             copy.submission_durations, copy.submission_limit, copy.submission_hint_de, copy.submission_hint_en),
            (True, opens, None, [20, 45], 2, "Hinweis", "Hint"),
        )
        copied = copy.tracks.get()
        self.assertNotEqual(copied.pk, track.pk)
        self.assertEqual((copied.name_de, copied.name_en, copied.color, copied.position), ("Technik", "Tech", "teal", 4))
        self.assertFalse(Item.objects.filter(event=copy).exists())
        self.assertEqual(Item.objects.filter(event=self.event).count(), 1)
