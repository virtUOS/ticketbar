# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase

FROM = [("registrations", "0007_alter_timelineentry_kind")]
TO = [("registrations", "0008_registration_name_parts")]


class NamePartsMigrationTests(TransactionTestCase):
    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_names_are_split(self):
        executor = MigrationExecutor(connection)
        executor.migrate(FROM)
        # State with every other app at its latest migration, only registrations rolled back.
        leaves = [n for n in executor.loader.graph.leaf_nodes() if n[0] != "registrations"]
        old = executor.loader.project_state(FROM + leaves).apps
        Org = old.get_model("organizers", "Organizer")
        Event = old.get_model("events", "Event")
        Quota = old.get_model("events", "Quota")
        Reg = old.get_model("registrations", "Registration")
        from django.utils import timezone

        org = Org.objects.create(name="O", slug="o", contact_email="o@x.de", consent_label="O")
        now = timezone.now()
        event = Event.objects.create(
            organizer=org, title="E", slug="e", starts_at=now, ends_at=now
        )
        quota = Quota.objects.create(event=event, name="Q", seats=10)
        for i, name in enumerate(["Kim Muster", "Muster", "Anna Lena  Muster"]):
            Reg.objects.create(
                event=event, quota=quota, name=name, email=f"p{i}@x.de",
                language="de", status="confirmed", token=f"t{i}",
            )

        executor = MigrationExecutor(connection)
        executor.migrate(TO)
        new = executor.loader.project_state(TO + leaves).apps
        rows = new.get_model("registrations", "Registration").objects.order_by("email")
        self.assertEqual(
            [(r.title, r.first_name, r.last_name, r.name) for r in rows],
            [
                ("", "Kim", "Muster", "Kim Muster"),
                ("", "", "Muster", "Muster"),
                ("", "Anna Lena", "Muster", "Anna Lena  Muster"),
            ],
        )
