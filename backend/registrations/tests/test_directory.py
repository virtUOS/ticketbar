# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils.timezone import now
from rest_framework.test import APIClient

from events.models import Event
from events.testing import make_event, make_organizer
from organizers.models import OrganizerFolder

URL = "/api/public/directory/"


@override_settings(
    TICKETBAR_THROTTLE_WRITE="1000/hour", TICKETBAR_THROTTLE_READ="1000/hour"
)
class DirectoryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()

    def get(self):
        return self.client.get(URL).json()

    def test_counts_exclude_draft_locked_past_unlisted(self):
        org = make_organizer(slug="uos", name="UOS")
        t = now()
        make_event(org, slug="ok")
        make_event(org, slug="entwurf", status=Event.Status.DRAFT)
        make_event(org, slug="gesperrt", locked_by_admin=True)
        make_event(org, slug="vorbei", starts_at=t - timedelta(days=2),
                   ends_at=t - timedelta(days=1))
        make_event(org, slug="versteckt", listed=False)
        self.assertEqual(
            self.get()["organizers"],
            [{"slug": "uos", "name": "UOS", "folder": None, "count": 1}],
        )

    def test_paused_counts(self):
        org = make_organizer(slug="uos")
        make_event(org, status=Event.Status.PAUSED)
        self.assertEqual(self.get()["organizers"][0]["count"], 1)

    def test_folder_count_is_subtree_sum(self):
        a = OrganizerFolder.objects.create(name="A", slug="a")
        b = OrganizerFolder.objects.create(name="B", slug="b", parent=a)
        oa = make_organizer(slug="oa", folder=a)
        ob = make_organizer(slug="ob", folder=b)
        make_event(oa)
        make_event(oa)
        make_event(ob)
        body = self.get()
        self.assertEqual(
            body["folders"],
            [
                {"slug": "a", "name": "A", "parent": None, "count": 3},
                {"slug": "b", "name": "B", "parent": "a", "count": 1},
            ],
        )
        self.assertEqual(
            {o["slug"]: o["folder"] for o in body["organizers"]}, {"oa": "a", "ob": "b"}
        )

    def test_empty_folders_and_organizers_omitted(self):
        f = OrganizerFolder.objects.create(name="F", slug="f")
        OrganizerFolder.objects.create(name="Leer", slug="leer")
        org = make_organizer(slug="o", folder=f)
        make_organizer(slug="leer-org")
        make_event(org, locked_by_admin=True)
        make_event(org, listed=False)
        self.assertEqual(self.get(), {"folders": [], "organizers": []})

    def test_organizer_without_folder_is_top_level(self):
        make_event(make_organizer(slug="o"))
        (o,) = self.get()["organizers"]
        self.assertIsNone(o["folder"])

    def test_sorted_by_name(self):
        for name in ("Zeta", "Alpha"):
            make_event(make_organizer(name=name))
        self.assertEqual([o["name"] for o in self.get()["organizers"]], ["Alpha", "Zeta"])

    def test_get_is_public_and_readonly(self):
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.client.post(URL, {}, format="json").status_code, 405)
