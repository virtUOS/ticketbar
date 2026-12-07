# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from events.testing import make_event, make_organizer
from manage.tests.base import ManageTestCase
from organizers.models import LoginRule, Membership, Organizer, OrganizerFolder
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
        # May create events for HOI via login rule, but is no member.
        self.creator = self.make_user(claims={"groups": ["/hoi/orga"]})
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        self.hoi_member = self.make_user()
        Membership.objects.create(organizer=self.hoi, user=self.hoi_member, role="member")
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

    def test_system_admin_sets_folder(self):
        folder = OrganizerFolder.objects.create(name="Uni", slug="uni")
        url = "/api/manage/organizers/hoi/"
        resp = self.as_user(self.sysadmin).patch(url, {"folder": folder.pk}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["folder"], folder.pk)
        self.hoi.refresh_from_db()
        self.assertEqual(self.hoi.folder, folder)
        resp = self.as_user(self.sysadmin).patch(url, {"folder": None}, format="json")
        self.assertIsNone(resp.json()["folder"])

    def test_org_admin_cannot_set_folder(self):
        folder = OrganizerFolder.objects.create(name="Uni", slug="uni")
        resp = self.as_user(self.hoi_admin).patch(
            "/api/manage/organizers/hoi/", {"folder": folder.pk, "name": "Neu"}, format="json"
        )
        self.assertEqual(resp.status_code, 403)
        self.hoi.refresh_from_db()
        self.assertEqual(self.hoi.name, "HOI")
        self.assertIsNone(self.hoi.folder)

    def test_org_admin_patch_without_folder_still_works(self):
        resp = self.as_user(self.hoi_admin).patch(
            "/api/manage/organizers/hoi/", {"name": "Neu"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("folder", resp.json())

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


class RulesTests(OrganizerSetup):
    url = "/api/manage/organizers/hoi/rules/"

    def post(self, user, data, url=None):
        return self.as_user(user).post(url or self.url, data, format="json")

    def test_list_for_members_and_admins(self):
        rule = LoginRule.objects.get()
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        for user in (self.hoi_admin, self.hoi_member, self.sysadmin):
            resp = self.as_user(user).get(self.url)
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["groups_claim"], "groups")
            self.assertEqual(
                [r["all_accounts"] for r in body["rules"]], [True, False]
            )
            self.assertEqual(
                body["rules"][1],
                {"id": rule.pk, "all_accounts": False, "claim_key": "groups", "claim_values": ["hoi/orga"]},
            )
        self.assertEqual(self.as_user(self.km_admin).get(self.url).status_code, 404)

    def test_rule_only_user_cannot_list_rules(self):
        self.assertEqual(self.as_user(self.creator).get(self.url).status_code, 404)
        self.assertEqual(
            self.as_user(self.creator).get("/api/manage/organizers/hoi/members/").status_code, 404
        )

    def test_create_claim_rule_normalized(self):
        resp = self.post(
            self.hoi_admin,
            {"claim_key": " groups ", "claim_values": [" /virtUOS/ ", "virtUOS", "zfw"]},
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["claim_key"], "groups")
        self.assertEqual(resp.json()["claim_values"], ["virtUOS", "zfw"])
        self.assertEqual(
            LoginRule.objects.get(pk=resp.json()["id"]).claim_values, ["virtUOS", "zfw"]
        )

    def test_all_accounts_ignores_claim_fields_and_is_unique(self):
        resp = self.post(
            self.hoi_admin, {"all_accounts": True, "claim_key": "x", "claim_values": ["y"]}
        )
        self.assertEqual(resp.status_code, 201)
        rule = LoginRule.objects.get(pk=resp.json()["id"])
        self.assertEqual((rule.claim_key, rule.claim_values), ("", []))
        # Every OIDC account may now create events.
        resp = self.as_user(self.nobody).get("/api/manage/organizers/")
        self.assertEqual([o["slug"] for o in resp.json()], ["hoi"])
        resp = self.post(self.hoi_admin, {"all_accounts": True})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"all_accounts": ["duplicate"]}})

    def test_duplicate_value_set_in_other_order(self):
        data = {"claim_key": "affiliation", "claim_values": ["a", "b"]}
        self.assertEqual(self.post(self.hoi_admin, data).status_code, 201)
        resp = self.post(self.hoi_admin, {"claim_key": "affiliation", "claim_values": ["b", "a"]})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"]["claim_values"], ["duplicate"])
        # Other claim key or other organizer is fine.
        self.assertEqual(
            self.post(self.hoi_admin, {"claim_key": "other", "claim_values": ["a", "b"]}).status_code,
            201,
        )
        self.assertEqual(
            self.post(self.km_admin, data, "/api/manage/organizers/km/rules/").status_code, 201
        )

    def test_validation_codes(self):
        cases = [
            ({"claim_key": "groups", "claim_values": []}, {"claim_values": ["required"]}),
            ({"claim_key": "groups", "claim_values": ["  "]}, {"claim_values": ["required"]}),
            ({"claim_key": "groups"}, {"claim_values": ["required"]}),
            ({"claim_key": " ", "claim_values": ["x"]}, {"claim_key": ["required"]}),
            ({"claim_key": "groups", "claim_values": "x"}, {"claim_values": ["invalid"]}),
            ({"claim_key": "groups", "claim_values": ["x", 5]}, {"claim_values": ["invalid"]}),
            ({"claim_key": "groups", "claim_values": [str(i) for i in range(51)]},
             {"claim_values": ["max_length"]}),
            ({"claim_key": "groups", "claim_values": ["x" * 256]}, {"claim_values": ["max_length"]}),
            ({"claim_key": "k" * 256, "claim_values": ["x"]}, {"claim_key": ["max_length"]}),
        ]
        for data, fields in cases:
            with self.subTest(data=str(data)[:60]):
                resp = self.post(self.hoi_admin, data)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid", "fields": fields})
        self.assertEqual(LoginRule.objects.count(), 1)

    def test_delete_rule(self):
        rule = LoginRule.objects.get()
        other = LoginRule.objects.create(organizer=self.km, all_accounts=True)
        client = self.as_user(self.hoi_admin)
        # A rule of another organizer is not reachable through this one.
        self.assertEqual(client.delete(f"{self.url}{other.pk}/").status_code, 404)
        self.assertEqual(client.delete(f"{self.url}99999/").status_code, 404)
        self.assertEqual(client.delete(f"{self.url}{rule.pk}/").status_code, 204)
        self.assertFalse(LoginRule.objects.filter(pk=rule.pk).exists())

    def test_write_rights(self):
        rule = LoginRule.objects.get()
        data = {"claim_key": "k", "claim_values": ["v"]}
        # Members read but do not write.
        self.assertEqual(self.post(self.hoi_member, data).status_code, 403)
        self.assertEqual(
            self.as_user(self.hoi_member).delete(f"{self.url}{rule.pk}/").status_code, 403
        )
        # Rule-only users see the organizer but are no admins; other admins see nothing.
        self.assertEqual(self.post(self.creator, data).status_code, 403)
        self.assertEqual(self.as_user(self.creator).delete(f"{self.url}{rule.pk}/").status_code, 403)
        self.assertEqual(self.post(self.km_admin, data).status_code, 404)
        self.assertEqual(self.post(None, data).status_code, 403)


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
