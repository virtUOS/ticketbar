# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.test import TestCase, override_settings

from accounts.roles import (
    creatable_organizers,
    groups_of,
    is_organizer_admin,
    is_system_admin,
)
from accounts.testing import make_user
from organizers.models import GroupGrant, Organizer, OrganizerAdmin


class RolesTests(TestCase):
    def setUp(self):
        self.hoi = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        self.km = Organizer.objects.create(
            name="KM", slug="km", contact_email="k@x.de", consent_label="KM"
        )

    def test_groups_of_reads_claim_list_and_strips_slashes(self):
        u = make_user(claims={"groups": ["/hoi/orga", "staff"]})
        self.assertEqual(groups_of(u), frozenset({"hoi/orga", "staff"}))

    def test_groups_of_accepts_single_string(self):
        self.assertEqual(groups_of(make_user(claims={"groups": "x"})), frozenset({"x"}))

    @override_settings(OIDC_GROUPS_CLAIM="roles")
    def test_groups_of_uses_configured_claim(self):
        u = make_user(claims={"roles": ["a"], "groups": ["b"]})
        self.assertEqual(groups_of(u), frozenset({"a"}))

    def test_creatable_organizers_via_group_grant(self):
        GroupGrant.objects.create(organizer=self.hoi, group="hoi/orga")
        u = make_user(claims={"groups": ["/hoi/orga"]})
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    def test_wildcard_grant_allows_every_oidc_account(self):
        GroupGrant.objects.create(organizer=self.hoi, group="*")
        self.assertIn(self.hoi, creatable_organizers(make_user(claims={})))

    def test_participant_without_grant_gets_nothing(self):
        GroupGrant.objects.create(organizer=self.hoi, group="hoi/orga")
        u = make_user(claims={"groups": ["students"]})
        self.assertEqual(list(creatable_organizers(u)), [])

    def test_system_admin_sees_all(self):
        self.assertEqual(
            set(creatable_organizers(make_user(is_staff=True))), {self.hoi, self.km}
        )

    def test_organizer_admin_sees_own_organizer_once(self):
        u = make_user(claims={"groups": ["g"]})
        OrganizerAdmin.objects.create(organizer=self.hoi, user=u)
        GroupGrant.objects.create(organizer=self.hoi, group="g")
        GroupGrant.objects.create(organizer=self.hoi, group="*")
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    def test_non_oidc_account_gets_nothing(self):
        GroupGrant.objects.create(organizer=self.hoi, group="*")
        u = make_user()
        u.subject = None
        u.save()
        self.assertEqual(list(creatable_organizers(u)), [])

    def test_anonymous_gets_nothing(self):
        from django.contrib.auth.models import AnonymousUser

        GroupGrant.objects.create(organizer=self.hoi, group="*")
        self.assertEqual(list(creatable_organizers(AnonymousUser())), [])

    def test_is_system_admin(self):
        self.assertTrue(is_system_admin(make_user(is_staff=True)))
        self.assertFalse(is_system_admin(make_user()))

    def test_is_organizer_admin(self):
        u = make_user()
        self.assertFalse(is_organizer_admin(u, self.hoi))
        OrganizerAdmin.objects.create(organizer=self.hoi, user=u)
        self.assertTrue(is_organizer_admin(u, self.hoi))
        self.assertFalse(is_organizer_admin(u, self.km))
        self.assertTrue(is_organizer_admin(make_user(is_staff=True), self.km))
