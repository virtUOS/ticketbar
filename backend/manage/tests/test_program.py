# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from unittest import mock

from django.core import mail
from django.utils import timezone

from events.models import Event
from manage.serializers.program import ItemPatchSerializer
from manage.tests.test_events import EventSetup, add_registration
from program.models import Contributor, Item, Track
from registrations.models import TimelineEntry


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
        for value in (0, -1, "x", "1.5"):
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


class ItemApiTests(EventSetup):
    def items_url(self, suffix=""):
        return self.url(suffix=f"items/{suffix}")

    def submission(self, title="Talk", *, status="submitted", lang="de", reg=None, **kw):
        reg = reg or add_registration(self.event, self.quota, "confirmed")
        if reg.language != lang:
            reg.language = lang
            reg.save(update_fields=["language"])
        item = Item.objects.create(
            event=self.event, title_de=title if lang == "de" else "",
            title_en=title if lang == "en" else "", duration_minutes=30,
            status=status, submitted_by=reg, **kw,
        )
        Contributor.objects.create(item=item, position=0, name=reg.name, registration=reg)
        return item

    def team_item(self, title="Pause", **kw):
        return Item.objects.create(
            event=self.event, title_de=title, duration_minutes=15, status="accepted", **kw
        )

    def test_list_filters_and_pending(self):
        track = Track.objects.create(event=self.event, name_de="T")
        a = self.submission("A", track=track, internal_note="intern")
        b = self.submission("B", status="accepted")
        self.submission("C", status="withdrawn")
        self.team_item("Pause", kind="break")
        resp = self.as_user(self.member).get(self.items_url())
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(len(body["items"]), 4)
        self.assertEqual(body["pending_notifications"], 1)
        first = body["items"][0]
        self.assertEqual(first["id"], a.pk)
        self.assertEqual(first["internal_note"], "intern")
        self.assertEqual(first["track"], track.pk)
        self.assertEqual(first["submitted_by"]["id"], a.submitted_by_id)
        self.assertEqual(
            set(first["submitted_by"]), {"id", "name", "email", "status"}
        )
        self.assertEqual(first["contributors"][0]["registration"], a.submitted_by_id)
        self.assertIsNone(body["items"][3]["submitted_by"])
        ids = lambda q: [i["id"] for i in self.client.get(self.items_url(q)).json()["items"]]  # noqa: E731
        self.assertEqual(ids("?status=accepted"), [b.pk, body["items"][3]["id"]])
        self.assertEqual(ids(f"?track={track.pk}"), [a.pk])
        self.assertEqual(ids("?kind=break"), [body["items"][3]["id"]])
        self.assertEqual(self.client.get(self.items_url("?status=x")).status_code, 400)

    def test_team_creates_session(self):
        track = Track.objects.create(event=self.event, name_de="T")
        resp = self.as_user(self.member).post(
            self.items_url(),
            {
                "kind": "session", "title_de": "Eröffnung", "title_en": "Opening",
                "abstract_de": "Text", "duration_minutes": 45, "track": track.pk,
                "contributors": [{"name": "Ada", "affiliation": "Uni"}, {"name": "Bob"}],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        self.assertEqual((body["status"], body["submitted_by"]), ("accepted", None))
        self.assertEqual([c["name"] for c in body["contributors"]], ["Ada", "Bob"])
        item = Item.objects.get(pk=body["id"])
        self.assertEqual((item.title_en, item.track_id, item.duration_minutes), ("Opening", track.pk, 45))

    def test_create_validation(self):
        foreign = Track.objects.create(event=self.km_event, name_de="F")
        for data, fields in (
            ({"duration_minutes": 10}, {"title_de": ["required"]}),
            ({"title_de": "A", "duration_minutes": 0}, {"duration_minutes": ["invalid"]}),
            ({"title_de": "A", "duration_minutes": 601}, {"duration_minutes": ["invalid"]}),
            ({"title_de": "A", "duration_minutes": 10, "kind": "x"}, {"kind": ["invalid"]}),
            ({"title_de": "A", "duration_minutes": 10, "track": foreign.pk}, {"track": ["invalid"]}),
            ({"title_de": "A", "duration_minutes": 10, "contributors": [{"name": ""}]}, {"contributors": ["required"]}),
        ):
            resp = self.as_user(self.member).post(self.items_url(), data, format="json")
            self.assertEqual(resp.status_code, 400, data)
            self.assertEqual(resp.json(), {"code": "invalid", "fields": fields}, data)
        self.assertFalse(Item.objects.exists())

    def test_patch_submission_and_contributors(self):
        item = self.submission("A")
        other = add_registration(self.event, self.quota, "confirmed")
        resp = self.as_user(self.member).patch(
            self.items_url(f"{item.pk}/"),
            {"title_en": "A en", "internal_note": "n", "duration_minutes": 20}, format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        item.refresh_from_db()
        self.assertEqual((item.title_en, item.internal_note, item.duration_minutes), ("A en", "n", 20))
        # Omitted contributors stay, own registration link is kept, a foreign one is dropped.
        self.assertEqual(item.contributors.count(), 1)
        resp = self.client.patch(
            self.items_url(f"{item.pk}/"),
            {"contributors": [
                {"name": "Neu", "registration": item.submitted_by_id},
                {"name": "Fremd", "affiliation": "X", "registration": other.pk},
            ]},
            format="json",
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        rows = list(item.contributors.values_list("position", "name", "registration_id"))
        self.assertEqual(rows, [(0, "Neu", item.submitted_by_id), (1, "Fremd", None)])
        resp = self.client.patch(self.items_url(f"{item.pk}/"), {"track": self.km_event.tracks.count() + 9999}, format="json")
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"track": ["invalid"]}})
        resp = self.client.patch(self.items_url(f"{item.pk}/"), {"title_de": "", "title_en": ""}, format="json")
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"title_de": ["required"]}})
        # A blank or invalid duration (sent as text by the dialog) is reported, not ignored.
        for value in ("", "x"):
            resp = self.client.patch(self.items_url(f"{item.pk}/"), {"duration_minutes": value}, format="json")
            self.assertEqual(resp.json(), {"code": "invalid", "fields": {"duration_minutes": ["invalid"]}}, value)

    def test_patch_never_overwrites_decision_fields(self):
        item = self.submission("A")
        notified = timezone.now()
        original = ItemPatchSerializer.is_valid

        def notify_meanwhile(serializer, *args, **kwargs):
            # A notification commits between the view's read and its save.
            Item.objects.filter(pk=item.pk).update(
                status="accepted", decided_at=notified, decision_notified_at=notified
            )
            return original(serializer, *args, **kwargs)

        with mock.patch.object(ItemPatchSerializer, "is_valid", notify_meanwhile):
            resp = self.as_user(self.member).patch(
                self.items_url(f"{item.pk}/"), {"internal_note": "n"}, format="json"
            )
        self.assertEqual(resp.status_code, 200, resp.content)
        item.refresh_from_db()
        self.assertEqual(item.internal_note, "n")
        self.assertEqual(item.status, "accepted")
        self.assertEqual(item.decided_at, notified)
        self.assertEqual(item.decision_notified_at, notified)
        self.assertIsNotNone(item.submitted_by_id)

    def test_delete_submission_409_team_item_ok(self):
        sub = self.submission()
        resp = self.as_user(self.member).delete(self.items_url(f"{sub.pk}/"))
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "item_is_submission"})
        mine = self.team_item()
        self.assertEqual(self.client.delete(self.items_url(f"{mine.pk}/")).status_code, 204)
        self.assertFalse(Item.objects.filter(pk=mine.pk).exists())

    def test_decide_and_undo_before_notify(self):
        item = self.submission()
        url = self.items_url(f"{item.pk}/decide/")
        resp = self.as_user(self.member).post(url, {"decision": "accepted"}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["status"], "accepted")
        item.refresh_from_db()
        self.assertIsNotNone(item.decided_at)
        resp = self.client.post(url, {"decision": "rejected"}, format="json")
        self.assertEqual(resp.json()["status"], "rejected")
        resp = self.client.post(url, {"decision": "submitted"}, format="json")
        self.assertEqual(resp.json()["status"], "submitted")
        item.refresh_from_db()
        self.assertIsNone(item.decided_at)
        for bad in ("withdrawn", "x", None, [], {}):
            resp = self.client.post(url, {"decision": bad}, format="json")
            self.assertEqual(resp.status_code, 400, bad)
        item.status = "withdrawn"
        item.save()
        resp = self.client.post(url, {"decision": "accepted"}, format="json")
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "not_editable"}))
        mine = self.team_item()
        resp = self.client.post(self.items_url(f"{mine.pk}/decide/"), {"decision": "rejected"}, format="json")
        self.assertEqual(resp.status_code, 409)

    def test_decide_after_notify_409(self):
        item = self.submission()
        self.as_user(self.member)
        self.client.post(self.items_url(f"{item.pk}/decide/"), {"decision": "accepted"}, format="json")
        self.assertEqual(self.client.post(self.items_url("notify/"), {}, format="json").json(), {"sent": 1})
        resp = self.client.post(self.items_url(f"{item.pk}/decide/"), {"decision": "rejected"}, format="json")
        self.assertEqual((resp.status_code, resp.json()), (409, {"code": "decision_notified"}))
        item.refresh_from_db()
        self.assertEqual(item.status, "accepted")

    def test_notify_writes_one_timeline_entry_per_item_and_is_idempotent(self):
        a = self.submission("A", status="accepted")
        b = self.submission("B", status="rejected")
        self.submission("C")  # undecided
        self.team_item()
        resp = self.as_user(self.member).post(self.items_url("notify/"), {"note_de": "Danke"}, format="json")
        self.assertEqual((resp.status_code, resp.json()), (200, {"sent": 2}))
        kinds = {
            e.data["item"]: e.kind
            for e in TimelineEntry.objects.filter(kind__in=["contribution_accepted", "contribution_rejected"])
        }
        self.assertEqual(
            kinds, {a.pk: "contribution_accepted", b.pk: "contribution_rejected"}
        )
        a.refresh_from_db()
        self.assertIsNotNone(a.decision_notified_at)
        self.assertEqual(self.client.post(self.items_url("notify/"), {}, format="json").json(), {"sent": 0})
        self.assertEqual(TimelineEntry.objects.filter(kind__startswith="contribution_a").count(), 1)
        self.assertEqual(self.client.get(self.items_url()).json()["pending_notifications"], 0)

    def test_notify_uses_note_in_registration_language(self):
        de = self.submission("Titel", status="accepted")
        en = self.submission("Title", status="accepted", lang="en")
        resp = self.as_user(self.member).post(
            self.items_url("notify/"), {"note_de": "Hallo", "note_en": "Hello"}, format="json"
        )
        self.assertEqual(resp.json(), {"sent": 2})
        entry = lambda i: TimelineEntry.objects.get(data__item=i.pk)  # noqa: E731
        self.assertEqual(entry(de).data, {"item": de.pk, "title": "Titel", "note": "Hallo"})
        self.assertEqual(entry(en).data, {"item": en.pk, "title": "Title", "note": "Hello"})
        self.assertEqual(
            self.client.post(self.items_url("notify/"), {"note_de": 5}, format="json").status_code, 400
        )

    def test_notify_for_cancelled_registration_sends_no_mail(self):
        reg = add_registration(self.event, self.quota, "cancelled")
        item = self.submission("A", status="accepted", reg=reg)
        with self.captureOnCommitCallbacks(execute=True):
            resp = self.as_user(self.member).post(self.items_url("notify/"), {}, format="json")
        self.assertEqual(resp.json(), {"sent": 1})
        item.refresh_from_db()
        self.assertIsNotNone(item.decision_notified_at)
        self.assertEqual(len(mail.outbox), 0)

    def test_read_only_member_cannot_notify(self):
        item = self.submission(status="accepted")
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        self.as_user(self.member)
        self.assertEqual(self.client.get(self.items_url()).status_code, 200)
        for method, suffix, body in (
            ("post", "notify/", {}),
            ("post", f"{item.pk}/decide/", {"decision": "rejected"}),
            ("post", "", {"title_de": "x", "duration_minutes": 5}),
            ("patch", f"{item.pk}/", {"internal_note": "x"}),
            ("delete", f"{item.pk}/", None),
        ):
            resp = getattr(self.client, method)(self.items_url(suffix), body, format="json")
            self.assertEqual(resp.status_code, 403, (method, suffix))
        item.refresh_from_db()
        self.assertIsNone(item.decision_notified_at)

    def test_foreign_event_item_404(self):
        foreign = Item.objects.create(
            event=self.km_event, title_de="F", duration_minutes=5, status="accepted"
        )
        self.as_user(self.member)
        for method, suffix, body in (
            ("patch", f"{foreign.pk}/", {"internal_note": "x"}),
            ("delete", f"{foreign.pk}/", None),
            ("post", f"{foreign.pk}/decide/", {"decision": "rejected"}),
        ):
            resp = getattr(self.client, method)(self.items_url(suffix), body, format="json")
            self.assertEqual(resp.status_code, 404, (method, suffix))
        self.assertEqual(self.as_user(self.nobody).get(self.items_url()).status_code, 404)

    def test_export_csv(self):
        reg = add_registration(self.event, self.quota, "confirmed", email="a@example.org")
        track = Track.objects.create(event=self.event, name_de="Technik")
        item = self.submission("=Talk", reg=reg, track=track, abstract_de="Kurz")
        Contributor.objects.create(item=item, position=1, name="Bob", affiliation="Uni")
        resp = self.as_user(self.member).get(self.items_url("export.csv"))
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        self.assertIn("attachment", resp["Content-Disposition"])
        lines = resp.content.decode("utf-8-sig").split("\r\n")
        self.assertEqual(
            lines[0],
            "ID;Art;Status;Titel;Track;Dauer (Min.);Tag;Beginn;Raum;Beitragende;"
            "Einreichende Person;E-Mail;Kurzfassung",
        )
        self.assertEqual(
            lines[1],
            f"{item.pk};Session;Eingereicht;'=Talk;Technik;30;;;;"
            f'"{reg.name}; Bob (Uni)";{reg.name};a@example.org;Kurz',
        )

        en = self.client.get(self.items_url("export.csv?lang=en")).content.decode("utf-8-sig")
        self.assertEqual(
            en.split("\r\n")[0],
            "ID;Type;Status;Title;Track;Duration (min);Day;Start;Room;Contributors;"
            "Submitted by;Email;Abstract",
        )
        self.assertIn(f"{item.pk};Session;Submitted;", en)

    def test_patch_cannot_change_kind(self):
        item = self.team_item()
        resp = self.as_user(self.member).patch(
            self.items_url(f"{item.pk}/"), {"kind": "session"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(self.items_url(f"{item.pk}/"), {"kind": "break"}, format="json")
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"kind": ["invalid"]}})
        item.refresh_from_db()
        self.assertEqual(item.kind, "session")
