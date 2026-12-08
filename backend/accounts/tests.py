# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Starter tests for the session endpoints; the OIDC machinery itself is
covered by basicbar-auth's package CI."""
from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.testing import make_user
from organizers.models import LoginRule, Membership, Organizer

User = get_user_model()


class WhoamiTests(TestCase):
    def test_anonymous(self):
        payload = self.client.get("/api/whoami/").json()
        self.assertFalse(payload["authenticated"])
        # An authoritative CSRF token is returned so the SPA can send unsafe
        # requests reliably (esp. cross-origin in dev).
        self.assertTrue(payload["csrf_token"])
        self.assertIn("content_default_language", payload)
        self.assertFalse(payload["can_create_events"])
        self.assertFalse(payload["is_system_admin"])
        self.assertEqual(payload["member_organizers"], [])
        self.assertEqual(payload["admin_organizers"], [])
        self.assertEqual(payload["creatable_organizers"], [])

    def test_authenticated(self):
        user = User.objects.create_user(username="frank", subject="abc-123")
        self.client.force_login(user)
        payload = self.client.get("/api/whoami/").json()
        self.assertTrue(payload["authenticated"])
        self.assertEqual(payload["username"], "frank")
        self.assertEqual(payload["subject"], "abc-123")
        self.assertFalse(payload["is_staff"])

    def test_whoami_flags(self):
        hoi = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        km = Organizer.objects.create(
            name="KM", slug="km", contact_email="k@x.de", consent_label="KM"
        )
        LoginRule.objects.create(organizer=hoi, claim_key="groups", claim_values=["hoi/orga"])
        user = make_user(claims={"groups": ["/hoi/orga"]})
        Membership.objects.create(organizer=km, user=user, role="admin")
        Membership.objects.create(organizer=hoi, user=user, role="member")
        self.client.force_login(user)
        payload = self.client.get("/api/whoami/").json()
        self.assertTrue(payload["can_create_events"])
        self.assertFalse(payload["is_system_admin"])
        self.assertEqual(payload["admin_organizers"], [{"slug": "km", "name": "KM"}])
        self.assertEqual(
            payload["member_organizers"],
            [
                {"slug": "hoi", "name": "HOI", "role": "member"},
                {"slug": "km", "name": "KM", "role": "admin"},
            ],
        )
        self.assertEqual(
            payload["creatable_organizers"],
            [{"slug": "hoi", "name": "HOI"}, {"slug": "km", "name": "KM"}],
        )

    def test_whoami_exposes_schedule_limits(self):
        payload = self.client.get("/api/whoami/").json()
        self.assertEqual(
            payload["schedule"],
            {
                "start_hour_min": 6,
                "start_hour_max": 22,
                "step_minutes": 15,
                "max_duration_minutes": 720,
                "max_days": 14,
            },
        )

    def test_whoami_groups_claim(self):
        payload = self.client.get("/api/whoami/").json()
        self.assertEqual(payload["groups_claim"], "groups")

    def test_whoami_flags_participant_and_sysadmin(self):
        Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        self.client.force_login(make_user(claims={"groups": ["students"]}))
        payload = self.client.get("/api/whoami/").json()
        self.assertFalse(payload["can_create_events"])
        self.assertEqual(payload["creatable_organizers"], [])
        self.client.force_login(make_user(is_staff=True))
        payload = self.client.get("/api/whoami/").json()
        self.assertTrue(payload["can_create_events"])
        self.assertTrue(payload["is_system_admin"])
        self.assertEqual(payload["admin_organizers"], [{"slug": "hoi", "name": "HOI"}])


class SetLanguageTests(TestCase):
    def test_sets_supported_language(self):
        user = User.objects.create_user(username="frank")
        self.client.force_login(user)
        response = self.client.post(
            "/api/whoami/language/", {"language": "de"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.language, "de")

    def test_rejects_unknown_language(self):
        user = User.objects.create_user(username="frank")
        self.client.force_login(user)
        response = self.client.post(
            "/api/whoami/language/", {"language": "xx"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_requires_authentication(self):
        response = self.client.post(
            "/api/whoami/language/", {"language": "de"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
