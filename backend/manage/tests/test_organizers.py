# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.contrib.auth import get_user_model

from events.testing import make_event, make_organizer
from manage.tests.base import ManageTestCase
from organizers.models import GroupGrant, Membership, Organizer
from venues.models import Venue


class OrganizerSetup(ManageTestCase):
    def setUp(self):
        self.hoi = make_organizer(name="HOI", slug="hoi")
        self.km = make_organizer(name="KM", slug="km")
        self.sysadmin = self.make_user(is_staff=True)
        self.hoi_admin = self.make_user(first_name="Hanna", last_name="Admin")
        Membership.objects.create(organizer=self.hoi, user=self.hoi_admin, role="admin")
        self.km_admin = self.make_user()
        Membership.objects.create(organizer=self.km, user=self.km_admin, role="admin")
        # May create events for HOI via group grant, but is no admin.
        self.creator = self.make_user(claims={"groups": ["/hoi/orga"]})
        GroupGrant.objects.create(organizer=self.hoi, group="hoi/orga")
        self.nobody = self.make_user()


class OrganizerListTests(OrganizerSetup):
    def test_anonymous_gets_403(self):
        resp = self.as_user(None).get("/api/manage/organizers/")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})

    def test_inactive_user_is_treated_as_anonymous(self):
        self.hoi_admin.is_active = False
        self.hoi_admin.save()
        resp = self.as_user(self.hoi_admin).get("/api/manage/organizers/")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})

    def test_list_shows_admin_and_creatable_organizers(self):
        resp = self.as_user(self.hoi_admin).get("/api/manage/organizers/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([o["slug"] for o in resp.json()], ["hoi"])
        self.assertTrue(resp.json()[0]["is_admin"])

        resp = self.as_user(self.creator).get("/api/manage/organizers/")
        self.assertEqual([o["slug"] for o in resp.json()], ["hoi"])
        self.assertFalse(resp.json()[0]["is_admin"])

        resp = self.as_user(self.nobody).get("/api/manage/organizers/")
        self.assertEqual(resp.json(), [])

    def test_system_admin_sees_all(self):
        resp = self.as_user(self.sysadmin).get("/api/manage/organizers/")
        self.assertEqual([o["slug"] for o in resp.json()], ["hoi", "km"])

    def test_create_only_for_system_admin(self):
        data = {
            "name": "Neu",
            "slug": "neu",
            "contact_email": "neu@x.de",
            "consent_label": "Neu",
        }
        resp = self.as_user(self.hoi_admin).post("/api/manage/organizers/", data, format="json")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})

        resp = self.as_user(self.sysadmin).post("/api/manage/organizers/", data, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["slug"], "neu")
        self.assertTrue(Organizer.objects.filter(slug="neu").exists())

    def test_post_without_csrf_token_is_forbidden(self):
        client = self.client_for(self.sysadmin, csrf=False)
        resp = client.post(
            "/api/manage/organizers/",
            {"name": "X", "slug": "x", "contact_email": "x@x.de", "consent_label": "X"},
            format="json",
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})
        self.assertFalse(Organizer.objects.filter(slug="x").exists())


class OrganizerDetailTests(OrganizerSetup):
    def test_detail_visibility(self):
        self.assertEqual(self.as_user(self.hoi_admin).get("/api/manage/organizers/hoi/").status_code, 200)
        self.assertEqual(self.as_user(self.creator).get("/api/manage/organizers/hoi/").status_code, 200)
        resp = self.as_user(self.km_admin).get("/api/manage/organizers/hoi/")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})
        self.assertEqual(self.as_user(None).get("/api/manage/organizers/hoi/").status_code, 403)

    def test_patch_rights(self):
        url = "/api/manage/organizers/hoi/"
        resp = self.as_user(self.creator).patch(url, {"name": "X"}, format="json")
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})
        resp = self.as_user(self.km_admin).patch(url, {"name": "X"}, format="json")
        self.assertEqual(resp.status_code, 404)
        resp = self.as_user(self.hoi_admin).patch(
            url, {"name": "HOI neu", "slug": "anders"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.hoi.refresh_from_db()
        self.assertEqual(self.hoi.name, "HOI neu")
        self.assertEqual(self.hoi.slug, "hoi")  # slug is fixed after creation

    def test_delete_only_system_admin_and_not_in_use(self):
        url = "/api/manage/organizers/hoi/"
        self.assertEqual(self.as_user(self.hoi_admin).delete(url).status_code, 403)
        make_event(organizer=self.hoi)
        resp = self.as_user(self.sysadmin).delete(url)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "organizer_in_use"})
        self.assertTrue(Organizer.objects.filter(slug="hoi").exists())

    def test_delete_removes_unused_organizer_with_its_venues(self):
        Venue.objects.create(
            organizer=self.km, name_de="Saal", street="S 1", postal_code="1", city="O"
        )
        resp = self.as_user(self.sysadmin).delete("/api/manage/organizers/km/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Organizer.objects.filter(slug="km").exists())
        self.assertFalse(Venue.objects.exists())

    def test_delete_refused_when_venue_used_by_other_organizers_event(self):
        venue = Venue.objects.create(
            organizer=self.km, name_de="Saal", street="S 1", postal_code="1", city="O"
        )
        make_event(organizer=self.hoi, venue=venue)
        resp = self.as_user(self.sysadmin).delete("/api/manage/organizers/km/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "organizer_in_use"})


class AdminsTests(OrganizerSetup):
    url = "/api/manage/organizers/hoi/admins/"

    def test_list_only_for_admins(self):
        resp = self.as_user(self.hoi_admin).get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            [{"user_id": self.hoi_admin.pk, "name": "Hanna Admin", "email": ""}],
        )
        self.assertEqual(self.as_user(self.creator).get(self.url).status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).get(self.url).status_code, 404)
        self.assertEqual(self.as_user(None).get(self.url).status_code, 403)

    def test_add_admin(self):
        resp = self.as_user(self.hoi_admin).post(
            self.url, {"user_id": self.nobody.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(
            Membership.objects.filter(role="admin", organizer=self.hoi, user=self.nobody).exists()
        )
        # Again: duplicate.
        resp = self.client.post(self.url, {"user_id": self.nobody.pk}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"user_id": ["duplicate"]}})

    def test_add_admin_requires_known_oidc_user(self):
        local = get_user_model().objects.create(username="lokal")  # no subject
        client = self.as_user(self.hoi_admin)
        for user_id in (local.pk, 999999):
            resp = client.post(self.url, {"user_id": user_id}, format="json")
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["code"], "invalid")
            self.assertIn("user_id", resp.json()["fields"])

    def test_add_admin_rights(self):
        data = {"user_id": self.nobody.pk}
        self.assertEqual(self.as_user(self.creator).post(self.url, data, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).post(self.url, data, format="json").status_code, 404)

    def test_remove_admin(self):
        Membership.objects.create(organizer=self.hoi, user=self.nobody, role="admin")
        resp = self.as_user(self.hoi_admin).delete(f"{self.url}{self.nobody.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(
            Membership.objects.filter(role="admin", organizer=self.hoi, user=self.nobody).exists()
        )
        resp = self.client.delete(f"{self.url}{self.nobody.pk}/")
        self.assertEqual(resp.status_code, 404)

    def test_cannot_remove_last_admin(self):
        resp = self.as_user(self.hoi_admin).delete(f"{self.url}{self.hoi_admin.pk}/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "last_admin"})
        self.assertTrue(Membership.objects.filter(role="admin", organizer=self.hoi).exists())
        # The system admin may.
        resp = self.as_user(self.sysadmin).delete(f"{self.url}{self.hoi_admin.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Membership.objects.filter(role="admin", organizer=self.hoi).exists())

    def test_remove_rights(self):
        url = f"{self.url}{self.hoi_admin.pk}/"
        self.assertEqual(self.as_user(self.creator).delete(url).status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).delete(url).status_code, 404)


class GrantsTests(OrganizerSetup):
    url = "/api/manage/organizers/hoi/grants/"

    def test_list_only_for_admins(self):
        resp = self.as_user(self.hoi_admin).get(self.url)
        self.assertEqual(resp.status_code, 200)
        grant = GroupGrant.objects.get()
        self.assertEqual(resp.json(), [{"id": grant.pk, "group": "hoi/orga"}])
        self.assertEqual(self.as_user(self.creator).get(self.url).status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).get(self.url).status_code, 404)

    def test_grant_wildcard_and_normalization(self):
        client = self.as_user(self.hoi_admin)
        resp = client.post(self.url, {"group": " /hoi/presse/ "}, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["group"], "hoi/presse")

        resp = client.post(self.url, {"group": "*"}, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["group"], "*")

        # Duplicate after normalisation: 400, never an IntegrityError.
        resp = client.post(self.url, {"group": "/hoi/orga"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"group": ["duplicate"]}})

        for empty in ("", "/", " // "):
            resp = client.post(self.url, {"group": empty}, format="json")
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["fields"], {"group": ["blank"]})

        self.assertEqual(
            sorted(self.hoi.group_grants.values_list("group", flat=True)),
            ["*", "hoi/orga", "hoi/presse"],
        )
        # Wildcard makes every OIDC account a creator.
        resp = self.as_user(self.nobody).get("/api/manage/organizers/")
        self.assertEqual([o["slug"] for o in resp.json()], ["hoi"])

    def test_same_group_for_other_organizer_is_fine(self):
        resp = self.as_user(self.km_admin).post(
            "/api/manage/organizers/km/grants/", {"group": "hoi/orga"}, format="json"
        )
        self.assertEqual(resp.status_code, 201)

    def test_delete_grant(self):
        grant = GroupGrant.objects.get()
        other = GroupGrant.objects.create(organizer=self.km, group="x")
        client = self.as_user(self.hoi_admin)
        # A grant of another organizer is not reachable through this one.
        self.assertEqual(client.delete(f"{self.url}{other.pk}/").status_code, 404)
        self.assertEqual(client.delete(f"{self.url}{grant.pk}/").status_code, 204)
        self.assertFalse(GroupGrant.objects.filter(pk=grant.pk).exists())

    def test_grant_rights(self):
        grant = GroupGrant.objects.get()
        data = {"group": "neu"}
        self.assertEqual(self.as_user(self.creator).post(self.url, data, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.creator).delete(f"{self.url}{grant.pk}/").status_code, 403)
        self.assertEqual(self.as_user(self.km_admin).post(self.url, data, format="json").status_code, 404)
        self.assertEqual(self.as_user(None).post(self.url, data, format="json").status_code, 403)


class ErrorShapeTests(OrganizerSetup):
    def test_validation_error_shape(self):
        resp = self.as_user(self.sysadmin).post(
            "/api/manage/organizers/",
            {"name": "", "slug": "hoi", "contact_email": "kein-mail"},
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json(),
            {
                "code": "invalid",
                "fields": {
                    "name": ["blank"],
                    "slug": ["unique"],
                    "contact_email": ["invalid"],
                    "consent_label": ["required"],
                },
            },
        )

    def test_invalid_json(self):
        resp = self.as_user(self.sysadmin).post(
            "/api/manage/organizers/", "{nope", content_type="application/json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid_json"})

    def test_method_not_allowed(self):
        resp = self.as_user(self.sysadmin).put("/api/manage/organizers/", {}, format="json")
        self.assertEqual(resp.status_code, 405)
        self.assertEqual(resp.json(), {"code": "method_not_allowed"})
