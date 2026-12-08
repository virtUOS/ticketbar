# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import TestCase, TransactionTestCase

from accounts.testing import make_user
from events.testing import make_organizer
from organizers.folders import check_parent, depth, height
from organizers.models import (
    Membership,
    Organizer,
    OrganizerFolder,
    OrganizerInvitation,
)
from organizers.rules import (
    claim_values_of,
    clean_rule_input,
    normalize_value,
    rule_matches,
)


class OrganizerModelTests(TestCase):
    def setUp(self):
        self.org = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )

    def _assert_duplicate_fails(self, create):
        with self.assertRaises(IntegrityError), transaction.atomic():
            create()

    def test_slug_unique(self):
        self._assert_duplicate_fails(
            lambda: Organizer.objects.create(
                name="X", slug="hoi", contact_email="x@x.de", consent_label="X"
            )
        )

    def test_membership_unique(self):
        u = make_user()
        Membership.objects.create(organizer=self.org, user=u, role="admin")
        self._assert_duplicate_fails(
            lambda: Membership.objects.create(organizer=self.org, user=u, role="admin")
        )

    def test_invitation_expires_after_14_days(self):
        inv = OrganizerInvitation.objects.create(
            organizer=self.org, email="a@x.de", role="member"
        )
        self.assertEqual(inv.expires_at, inv.created_at + timedelta(days=14))
        self.assertFalse(inv.is_expired())
        self.assertTrue(inv.is_expired(at=inv.created_at + timedelta(days=15)))
        self.assertTrue(len(inv.token) >= 32)

    def test_membership_rank(self):
        self.assertEqual(Membership.RANK, {"member": 0, "editor": 1, "admin": 2})


class AdminMigrationTests(TransactionTestCase):
    migrate_from = [("organizers", "0003_organizer_retention_days")]
    migrate_to = [("organizers", "0004_membership")]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_migration_turns_admins_into_admin_memberships(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        Organizer_ = old.get_model("organizers", "Organizer")
        Admin_ = old.get_model("organizers", "OrganizerAdmin")
        user_model = old.get_model("accounts", "User")
        org = Organizer_.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        u1 = user_model.objects.create(username="u1", subject="s1")
        u2 = user_model.objects.create(username="u2", subject="s2")
        Admin_.objects.create(organizer=org, user=u1)
        Admin_.objects.create(organizer=org, user=u2)

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new = executor.loader.project_state(self.migrate_to).apps
        Membership_ = new.get_model("organizers", "Membership")
        rows = list(Membership_.objects.values_list("user_id", "role", "added_by"))
        self.assertEqual(sorted(rows), sorted([(u1.pk, "admin", None), (u2.pk, "admin", None)]))

        # Backwards: admin memberships become OrganizerAdmin rows again.
        new_user_model = new.get_model("accounts", "User")
        u3 = new_user_model.objects.create(username="u3", subject="s3")
        Membership_.objects.create(organizer_id=org.pk, user=u3, role="member")
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        self.assertEqual(
            sorted(old.get_model("organizers", "OrganizerAdmin").objects.values_list("user_id", flat=True)),
            sorted([u1.pk, u2.pk]),
        )


class EditorToMemberMigrationTests(TransactionTestCase):
    migrate_from = [("organizers", "0008_delete_groupgrant")]
    migrate_to = [("organizers", "0009_editor_to_member")]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_editor_membership_and_invitation_migrated(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        org = old.get_model("organizers", "Organizer").objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        user_model = old.get_model("accounts", "User")
        users = [user_model.objects.create(username=f"u{i}", subject=f"s{i}") for i in range(3)]
        for user, role in zip(users, ("editor", "admin", "member")):
            old.get_model("organizers", "Membership").objects.create(
                organizer=org, user=user, role=role
            )
        old.get_model("organizers", "OrganizerInvitation").objects.create(
            organizer=org, email="e@x.de", role="editor", invited_by=users[1],
            expires_at="2099-01-01T00:00:00Z",
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new = executor.loader.project_state(self.migrate_to).apps
        roles = dict(new.get_model("organizers", "Membership").objects.values_list("user_id", "role"))
        self.assertEqual(roles, {users[0].pk: "member", users[1].pk: "admin", users[2].pk: "member"})
        self.assertEqual(
            list(new.get_model("organizers", "OrganizerInvitation").objects.values_list("role", flat=True)),
            ["member"],
        )


class PurgeOldInvitationsTests(TestCase):
    def test_purge_old_invitations(self):
        from django.utils import timezone

        from mailing.models import SentMail
        from organizers.invitations import purge_old

        org = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        now = timezone.now()

        def make(email, **kw):
            return OrganizerInvitation.objects.create(
                organizer=org, email=email, role="member", **kw
            )

        recent = make("a@x.de", expires_at=now - timedelta(days=29))
        old = make("b@x.de", expires_at=now - timedelta(days=31))
        open_ = make("c@x.de", expires_at=now + timedelta(days=5))
        old_done = make(
            "d@x.de", expires_at=now - timedelta(days=60),
            accepted_at=now - timedelta(days=31),
        )
        recent_done = make(
            "e@x.de", expires_at=now - timedelta(days=60),
            accepted_at=now - timedelta(days=29),
        )
        for key in (f"org-invite:{old.pk}", f"org-invite:{old.pk}:1",
                    f"org-invite:{recent.pk}", f"org-invite:{old.pk}0"):
            SentMail.objects.create(key=key, recipient="x@x.de", subject="s", body_text="b")
        self.assertEqual(purge_old(now=now), 2)
        self.assertEqual(
            set(OrganizerInvitation.objects.values_list("pk", flat=True)),
            {recent.pk, open_.pk, recent_done.pk},
        )
        self.assertFalse(old_done.pk in OrganizerInvitation.objects.values_list("pk", flat=True))
        self.assertEqual(
            set(SentMail.objects.values_list("key", flat=True)),
            {f"org-invite:{recent.pk}"},  # "<old.pk>0" names no invitation: orphan
        )

    def test_purge_removes_orphan_mails_of_deleted_invitations(self):
        from mailing.models import SentMail
        from organizers.invitations import purge_old

        org = Organizer.objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        live = OrganizerInvitation.objects.create(organizer=org, email="a@x.de", role="member")
        gone = live.pk + 100
        keys = [f"org-invite:{gone}", f"org-invite:{gone}:2",
                f"org-invite:{live.pk}", f"org-invite:{live.pk}:1", "other:1"]
        for key in keys:
            SentMail.objects.create(key=key, recipient="x@x.de", subject="s", body_text="b")
        purge_old()
        self.assertEqual(
            set(SentMail.objects.values_list("key", flat=True)),
            {f"org-invite:{live.pk}", f"org-invite:{live.pk}:1", "other:1"},
        )


class FolderDepthTests(TestCase):
    def folder(self, name, parent=None):
        return OrganizerFolder.objects.create(name=name, slug=name, parent=parent)

    def chain(self):
        a = self.folder("a")
        b = self.folder("b", a)
        c = self.folder("c", b)
        return a, b, c

    def test_depth_and_height(self):
        a, b, c = self.chain()
        self.assertEqual((depth(None), depth(a), depth(c)), (0, 1, 3))
        self.assertEqual((height(a), height(c)), (3, 1))

    def test_new_folder_under_level_three_is_too_deep(self):
        _a, b, c = self.chain()
        self.assertEqual(check_parent(None, c), "folder_too_deep")
        self.assertIsNone(check_parent(None, b))

    def test_moving_subtree_counts_its_height(self):
        _a, b, _c = self.chain()
        x = self.folder("x")
        y = self.folder("y", x)
        self.assertIsNone(check_parent(b, x))  # 1 + 2
        self.assertEqual(check_parent(b, y), "folder_too_deep")  # 2 + 2

    def test_cycle(self):
        a, _b, c = self.chain()
        self.assertEqual(check_parent(a, c), "folder_cycle")
        self.assertEqual(check_parent(a, a), "folder_cycle")

    def test_no_parent_is_fine(self):
        a, _b, _c = self.chain()
        self.assertIsNone(check_parent(a, None))
        self.assertIsNone(check_parent(None, None))

    def test_protect(self):
        a, b, _c = self.chain()
        with self.assertRaises(ProtectedError):
            a.delete()
        lone = self.folder("lone")
        make_organizer(folder=lone)
        with self.assertRaises(ProtectedError):
            lone.delete()


class RuleMatchingTests(TestCase):
    def test_clean_rule_input(self):
        self.assertEqual(
            clean_rule_input(" groups ", ["/virtUOS/", "virtUOS", " "]),
            ("groups", ["virtUOS"], {}),
        )
        self.assertEqual(clean_rule_input("", ["a"])[2], {"key": "required"})
        self.assertEqual(clean_rule_input("k", [])[2], {"values": "required"})
        self.assertEqual(clean_rule_input("k", "a")[2], {"values": "invalid"})
        self.assertEqual(clean_rule_input("k", ["x" * 256])[2], {"values": "max_length"})

    def test_rule_matching_shapes(self):
        k = "eduPersonAffiliation"
        self.assertTrue(rule_matches(False, k, ["employee"], {k: "employee"}))
        self.assertTrue(rule_matches(False, k, ["employee"], {k: ["student", "employee"]}))
        self.assertFalse(rule_matches(False, k, ["employee"], {}))
        self.assertFalse(rule_matches(False, k, ["employee"], None))
        self.assertFalse(rule_matches(False, k, ["employee"], {k: {"x": 1}}))
        self.assertTrue(rule_matches(False, k, ["7"], {k: [7, None, {"a": 1}]}))
        self.assertFalse(rule_matches(False, k, ["Employee"], {k: "employee"}))  # exact
        self.assertTrue(rule_matches(True, "", [], {}))

    def test_unusable_claim_types_and_booleans(self):
        for raw in ({"a": 1}, 5, True, None):
            with self.subTest(raw=raw):
                self.assertEqual(claim_values_of({"k": raw}, "k"), frozenset())
        self.assertEqual(claim_values_of({"k": [True, "", " ", "a"]}, "k"), frozenset({"a"}))
        self.assertEqual(claim_values_of({"k": ("a", "b")}, "k"), frozenset({"a", "b"}))

    def test_claims_not_a_dict(self):
        for claims in (["employee"], "employee", 5, True):
            with self.subTest(claims=claims):
                self.assertEqual(claim_values_of(claims, "k"), frozenset())
                self.assertFalse(rule_matches(False, "k", ["employee"], claims))

    def test_groups_claim_normalized(self):
        self.assertTrue(rule_matches(False, "groups", ["virtUOS"], {"groups": ["/virtUOS/"]}))
        self.assertEqual(normalize_value("groups", " /a/b/ "), "a/b")
        self.assertEqual(normalize_value("dept", " /a/ "), "/a/")


class GrantsToRulesMigrationTests(TransactionTestCase):
    migrate_from = [("organizers", "0005_organizerfolder_organizer_folder")]
    migrate_to = [("organizers", "0008_delete_groupgrant")]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_grants_become_rules_and_back(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        org = old.get_model("organizers", "Organizer").objects.create(
            name="HOI", slug="hoi", contact_email="h@x.de", consent_label="HOI"
        )
        Grant = old.get_model("organizers", "GroupGrant")
        Grant.objects.create(organizer=org, group="*")
        Grant.objects.create(organizer=org, group="hoi/orga")

        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_to)
        new = executor.loader.project_state(self.migrate_to).apps
        Rule = new.get_model("organizers", "LoginRule")
        rows = sorted(Rule.objects.values_list("all_accounts", "claim_key", "claim_values"))
        self.assertEqual(rows, [(False, "groups", ["hoi/orga"]), (True, "", [])])

        # Rules on another claim have no grant equivalent and are dropped.
        Rule.objects.create(organizer_id=org.pk, claim_key="affiliation", claim_values=["x"])
        executor = MigrationExecutor(connection)
        executor.migrate(self.migrate_from)
        old = executor.loader.project_state(self.migrate_from).apps
        self.assertEqual(
            sorted(old.get_model("organizers", "GroupGrant").objects.values_list("group", flat=True)),
            ["*", "hoi/orga"],
        )
