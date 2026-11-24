# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.testing import make_user
from organizers.models import GroupGrant, Organizer, OrganizerAdmin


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

    def test_admin_unique_per_organizer_and_user(self):
        u = make_user()
        OrganizerAdmin.objects.create(organizer=self.org, user=u)
        self._assert_duplicate_fails(
            lambda: OrganizerAdmin.objects.create(organizer=self.org, user=u)
        )

    def test_group_grant_unique_per_organizer_and_group(self):
        GroupGrant.objects.create(organizer=self.org, group="g")
        self._assert_duplicate_fails(
            lambda: GroupGrant.objects.create(organizer=self.org, group="g")
        )
