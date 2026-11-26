# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase

from accounts.testing import make_user
from organizers.models import GroupGrant, Membership, Organizer, OrganizerInvitation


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

    def test_group_grant_unique_per_organizer_and_group(self):
        GroupGrant.objects.create(organizer=self.org, group="g")
        self._assert_duplicate_fails(
            lambda: GroupGrant.objects.create(organizer=self.org, group="g")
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
