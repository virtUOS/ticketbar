# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from events.testing import make_event, make_organizer
from manage.tests.base import ManageTestCase
from organizers.models import LoginRule, Membership
from venues.models import Venue

VENUE = {
    "organizer": "hoi",
    "name_de": "Aula",
    "name_en": "Auditorium",
    "street": "Neuer Graben 29",
    "postal_code": "49074",
    "city": "Osnabrück",
    "room": "11/214",
    "directions_de": "Eingang links",
    "directions_en": "Entrance on the left",
    "accessibility_de": "Rampe",
    "accessibility_en": "Ramp",
    "map_url": "https://example.org/map",
}


class VenueSetup(ManageTestCase):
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
        self.nobody = self.make_user()
        self.aula = Venue.objects.create(
            organizer=self.hoi, name_de="Aula", street="S 1", postal_code="1", city="O"
        )
        self.km_saal = Venue.objects.create(
            organizer=self.km, name_de="KM-Saal", street="S 2", postal_code="2", city="O"
        )


class VenueListTests(VenueSetup):
    url = "/api/manage/venues/"

    def test_list_rights(self):
        for user in (self.hoi_admin, self.creator, self.sysadmin):
            resp = self.as_user(user).get(self.url, {"organizer": "hoi"})
            self.assertEqual(resp.status_code, 200, user)
            self.assertEqual([v["name_de"] for v in resp.json()], ["Aula"])
        resp = self.as_user(self.km_admin).get(self.url, {"organizer": "hoi"})
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(self.as_user(self.nobody).get(self.url, {"organizer": "hoi"}).status_code, 404)
        self.assertEqual(self.as_user(None).get(self.url, {"organizer": "hoi"}).status_code, 403)

    def test_list_requires_organizer(self):
        resp = self.as_user(self.hoi_admin).get(self.url)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"organizer": ["required"]}})

    def test_create(self):
        resp = self.as_user(self.hoi_admin).post(self.url, VENUE, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        for key, value in VENUE.items():
            self.assertEqual(body[key], value, key)
        self.assertTrue(body["is_active"])
        self.assertNotIn("name", body)
        venue = Venue.objects.get(pk=body["id"])
        self.assertEqual(venue.name_de, "Aula")
        self.assertEqual(venue.name_en, "Auditorium")
        self.assertEqual(venue.organizer, self.hoi)

    def test_create_in_english_session_with_only_german_name(self):
        data = {k: v for k, v in VENUE.items() if not k.endswith("_en")}
        resp = self.as_user(self.hoi_admin).post(
            self.url, data, format="json", HTTP_ACCEPT_LANGUAGE="en"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        venue = Venue.objects.get(pk=resp.json()["id"])
        self.assertEqual(venue.name_de, "Aula")

    def test_create_requires_german_name(self):
        data = {k: v for k, v in VENUE.items() if k != "name_de"}
        resp = self.as_user(self.hoi_admin).post(self.url, data, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"name_de": ["required"]})

    def test_create_rights(self):
        self.assertEqual(self.as_user(self.creator).post(self.url, VENUE, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).post(self.url, VENUE, format="json").status_code, 404)
        self.assertEqual(self.as_user(None).post(self.url, VENUE, format="json").status_code, 403)
        resp = self.as_user(self.hoi_admin).post(
            self.url, {**VENUE, "organizer": "gibtsnicht"}, format="json"
        )
        self.assertEqual(resp.status_code, 404)


class VenueDetailTests(VenueSetup):
    def url(self, venue=None):
        return f"/api/manage/venues/{(venue or self.aula).pk}/"

    def test_detail_visibility(self):
        resp = self.as_user(self.creator).get(self.url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["organizer"], "hoi")
        self.assertEqual(self.as_user(self.km_admin).get(self.url()).status_code, 404)
        self.assertEqual(self.as_user(self.hoi_admin).get("/api/manage/venues/999999/").status_code, 404)

    def test_patch(self):
        client = self.as_user(self.hoi_admin)
        resp = client.patch(
            self.url(), {"name_en": "Hall", "room": "1", "organizer": "km"}, format="json"
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        self.aula.refresh_from_db()
        self.assertEqual(self.aula.name_en, "Hall")
        self.assertEqual(self.aula.room, "1")
        self.assertEqual(self.aula.organizer, self.hoi)  # cannot be moved

        resp = client.patch(self.url(), {"name_de": ""}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"name_de": ["blank"]}})
        resp = client.patch(self.url(), {"name_de": None}, format="json")
        self.assertEqual(resp.status_code, 400)

    def test_patch_rights(self):
        self.assertEqual(
            self.as_user(self.creator).patch(self.url(), {"room": "x"}, format="json").status_code, 403
        )
        self.assertEqual(
            self.as_user(self.km_admin).patch(self.url(), {"room": "x"}, format="json").status_code, 404
        )

    def test_delete(self):
        self.assertEqual(self.as_user(self.creator).delete(self.url()).status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).delete(self.url()).status_code, 404)
        self.assertEqual(self.as_user(self.hoi_admin).delete(self.url()).status_code, 204)
        self.assertFalse(Venue.objects.filter(pk=self.aula.pk).exists())

    def test_venue_in_use_cannot_be_deleted(self):
        make_event(organizer=self.hoi, venue=self.aula)
        client = self.as_user(self.hoi_admin)
        resp = client.delete(self.url())
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "venue_in_use"})
        # Deactivating instead works.
        resp = client.patch(self.url(), {"is_active": False}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.aula.refresh_from_db()
        self.assertFalse(self.aula.is_active)
