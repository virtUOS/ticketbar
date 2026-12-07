# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.contrib.auth.models import AnonymousUser
from django.test import TestCase, override_settings

from accounts.roles import (
    admin_organizers,
    can_manage_event,
    creatable_organizers,
    is_organizer_admin,
    is_system_admin,
    managed_events,
    membership_role,
    rule_organizer_ids,
)
from accounts.testing import make_user
from events.models import TeamMember
from events.testing import make_event
from organizers.models import LoginRule, Membership, Organizer


class RolesTests(TestCase):
    def setUp(self):
        self.hoi = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        self.km = Organizer.objects.create(
            name="KM", slug="km", contact_email="k@x.de", consent_label="KM"
        )

    def test_creatable_organizers_via_group_rule(self):
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        u = make_user(claims={"groups": ["/hoi/orga"]})
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    def test_wildcard_grant_allows_every_oidc_account(self):
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        self.assertIn(self.hoi, creatable_organizers(make_user(claims={})))

    def test_participant_without_grant_gets_nothing(self):
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        u = make_user(claims={"groups": ["students"]})
        self.assertEqual(list(creatable_organizers(u)), [])

    def test_system_admin_sees_all(self):
        self.assertEqual(
            set(creatable_organizers(make_user(is_staff=True))), {self.hoi, self.km}
        )

    def test_organizer_admin_sees_own_organizer_once(self):
        u = make_user(claims={"groups": ["g"]})
        Membership.objects.create(organizer=self.hoi, user=u, role="admin")
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["g"])
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    def test_member_and_editor_may_create_but_are_not_admin(self):
        for role in ("member", "editor"):
            with self.subTest(role=role):
                u = make_user()
                Membership.objects.create(organizer=self.hoi, user=u, role=role)
                self.assertEqual(list(creatable_organizers(u)), [self.hoi])
                self.assertFalse(is_organizer_admin(u, self.hoi))
                self.assertEqual(list(admin_organizers(u)), [])
                self.assertEqual(membership_role(u, self.hoi), role)
                self.assertIsNone(membership_role(u, self.km))

    def test_local_account_membership_grants_nothing(self):
        u = make_user()
        Membership.objects.create(organizer=self.hoi, user=u, role="member")
        u.subject = None
        u.save()
        self.assertEqual(list(creatable_organizers(u)), [])

    def test_membership_role_levels(self):
        u = make_user()
        Membership.objects.create(organizer=self.hoi, user=u, role="member")
        Membership.objects.create(organizer=self.km, user=u, role="admin")
        self.assertEqual(membership_role(u, self.km), "admin")
        sysadmin = make_user(is_staff=True)
        self.assertEqual(membership_role(sysadmin, self.hoi), "admin")
        Membership.objects.create(organizer=self.hoi, user=sysadmin, role="member")
        self.assertEqual(membership_role(sysadmin, self.hoi), "member")
        self.assertIsNone(membership_role(AnonymousUser(), self.hoi))

    def test_non_oidc_account_gets_nothing(self):
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        u = make_user()
        u.subject = None
        u.save()
        self.assertEqual(list(creatable_organizers(u)), [])

    def test_anonymous_gets_nothing(self):
        from django.contrib.auth.models import AnonymousUser

        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        self.assertEqual(list(creatable_organizers(AnonymousUser())), [])

    def test_is_system_admin(self):
        self.assertTrue(is_system_admin(make_user(is_staff=True)))
        self.assertFalse(is_system_admin(make_user()))

    def test_is_organizer_admin(self):
        u = make_user()
        self.assertFalse(is_organizer_admin(u, self.hoi))
        Membership.objects.create(organizer=self.hoi, user=u, role="admin")
        self.assertTrue(is_organizer_admin(u, self.hoi))
        self.assertFalse(is_organizer_admin(u, self.km))
        self.assertTrue(is_organizer_admin(make_user(is_staff=True), self.km))

    def test_creatable_via_claim_rule(self):
        LoginRule.objects.create(
            organizer=self.hoi,
            claim_key="eduPersonAffiliation",
            claim_values=["employee", "faculty"],
        )
        yes = make_user(claims={"eduPersonAffiliation": "faculty"})
        no = make_user(claims={"eduPersonAffiliation": "student"})
        self.assertEqual(list(creatable_organizers(yes)), [self.hoi])
        self.assertNotIn(self.hoi, creatable_organizers(no))

    def test_group_rule_normalizes_slashes(self):
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        u = make_user(claims={"groups": ["/hoi/orga/"]})
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    @override_settings(OIDC_GROUPS_CLAIM="roles")
    def test_groups_claim_name_is_configurable(self):
        LoginRule.objects.create(organizer=self.hoi, claim_key="roles", claim_values=["a/b"])
        u = make_user(claims={"roles": ["/a/b"], "groups": ["x"]})
        self.assertEqual(list(creatable_organizers(u)), [self.hoi])

    def test_local_account_never_matches(self):
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        u = make_user()
        u.subject = ""
        u.save()
        self.assertNotIn(self.hoi, creatable_organizers(u))
        self.assertEqual(rule_organizer_ids(u), set())

    def test_constant_query_count(self):
        u = make_user(claims={"groups": ["g"]})
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        with self.assertNumQueries(1):
            rule_organizer_ids(u)
        for i in range(5):
            LoginRule.objects.create(organizer=self.km, claim_key="k", claim_values=[str(i)])
        with self.assertNumQueries(1):
            rule_organizer_ids(u)
        with self.assertNumQueries(2):  # rules + organizers
            list(creatable_organizers(u))

    def test_organizers_ordered_by_name(self):
        Organizer.objects.create(
            name="ABC", slug="abc", contact_email="a@x.de", consent_label="ABC"
        )
        self.assertEqual(
            list(Organizer.objects.values_list("name", flat=True)), ["ABC", "HOI", "KM"]
        )


class ManageEventTests(TestCase):
    def setUp(self):
        self.hoi = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        self.km = Organizer.objects.create(
            name="KM", slug="km", contact_email="k@x.de", consent_label="KM"
        )
        self.ev = make_event(organizer=self.hoi)
        self.other = make_event(organizer=self.km)

    def test_can_manage_event_matrix(self):
        team = make_user()
        TeamMember.objects.create(event=self.ev, user=team)
        hoi_admin = make_user()
        Membership.objects.create(organizer=self.hoi, user=hoi_admin, role="admin")
        km_admin = make_user()
        Membership.objects.create(organizer=self.km, user=km_admin, role="admin")
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        participant = make_user(claims={"groups": ["students"]})
        sysadmin = make_user(is_staff=True)
        cases = [
            (team, True),
            (hoi_admin, True),
            (km_admin, False),
            (participant, False),
            (sysadmin, True),
            (AnonymousUser(), False),
        ]
        for user, expected in cases:
            with self.subTest(user=str(user)):
                self.assertIs(can_manage_event(user, self.ev), expected)
        self.assertFalse(can_manage_event(team, self.other))
        self.assertTrue(can_manage_event(km_admin, self.other))

    def test_member_without_team_cannot_manage_event(self):
        u = make_user()
        Membership.objects.create(organizer=self.hoi, user=u, role="member")
        self.assertFalse(can_manage_event(u, self.ev))
        self.assertEqual(list(managed_events(u)), [])

    def test_admin_of_organizer_grants_others_nothing(self):
        # Both memberships join the same organizer: B's admin row must never
        # lend A (member/editor, not on the team) any admin right.
        b = make_user()
        Membership.objects.create(organizer=self.hoi, user=b, role="admin")
        for role in ("member", "editor"):
            with self.subTest(role=role):
                a = make_user()
                Membership.objects.create(organizer=self.hoi, user=a, role=role)
                self.assertEqual(list(admin_organizers(a)), [])
                self.assertEqual(list(managed_events(a)), [])
                self.assertFalse(can_manage_event(a, self.ev))
        self.assertTrue(can_manage_event(b, self.ev))

    def test_admin_membership_manages_all_events(self):
        u = make_user()
        Membership.objects.create(organizer=self.hoi, user=u, role="admin")
        second = make_event(organizer=self.hoi)
        self.assertTrue(can_manage_event(u, second))
        self.assertEqual(set(managed_events(u)), {self.ev, second})

    def test_inactive_user_cannot_manage(self):
        u = make_user(is_staff=True, is_active=False)
        with self.assertNumQueries(0):
            self.assertFalse(can_manage_event(u, self.ev))
        with self.assertNumQueries(0):
            self.assertFalse(can_manage_event(AnonymousUser(), self.ev))

    def test_managed_events_distinct(self):
        u = make_user()
        Membership.objects.create(organizer=self.hoi, user=u, role="admin")
        TeamMember.objects.create(event=self.ev, user=u)
        second = make_event(organizer=self.hoi)
        TeamMember.objects.create(event=self.other, user=u)
        TeamMember.objects.create(event=self.other, user=make_user())
        with self.assertNumQueries(1):
            ids = list(managed_events(u).values_list("pk", flat=True))
        self.assertEqual(sorted(ids), sorted([self.ev.pk, second.pk, self.other.pk]))
        self.assertEqual(
            set(managed_events(make_user(is_staff=True))),
            {self.ev, second, self.other},
        )
        self.assertEqual(list(managed_events(make_user())), [])
        self.assertEqual(list(managed_events(AnonymousUser())), [])

    def test_admin_organizers(self):
        u = make_user()
        Membership.objects.create(organizer=self.km, user=u, role="admin")
        LoginRule.objects.create(organizer=self.hoi, all_accounts=True)
        self.assertEqual(list(admin_organizers(u)), [self.km])
        self.assertEqual(
            list(admin_organizers(make_user(is_staff=True))), [self.hoi, self.km]
        )
        self.assertEqual(list(admin_organizers(AnonymousUser())), [])
