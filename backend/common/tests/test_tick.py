# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""The background run: all steps, idempotent, isolated failures."""
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from events.models import Event, Quota
from organizers.models import GroupGrant, Organizer
from registrations.models import Registration


def run_tick():
    out = StringIO()
    call_command("tick", stdout=out)
    return out.getvalue()


class TickTests(TestCase):
    def test_tick_runs_all_steps_and_is_idempotent(self):
        first = run_tick()
        steps = (
            "release_quotas",
            "expire_unverified",
            "promote",
            "catch_up",
            "retry_pending",
        )
        self.assertEqual(
            [line.split(":")[0] for line in first.splitlines()], list(steps)
        )
        for step in steps:
            self.assertIn(f"{step}: 0", first)
        self.assertEqual(run_tick(), first)

    def test_tick_promotes_published_events_with_waiters(self):
        org = Organizer.objects.create(
            name="Org", slug="org", contact_email="o@example.org"
        )
        now = timezone.now()
        event = Event.objects.create(
            organizer=org,
            slug="e",
            title="E",
            starts_at=now + timedelta(days=5),
            ends_at=now + timedelta(days=5, hours=2),
            status=Event.Status.PUBLISHED,
            require_email_verification=False,
        )
        quota = Quota.objects.create(event=event, name="Q", seats=1)
        Registration.objects.create(
            event=event,
            quota=quota,
            email="w@example.org",
            name="W",
            language="de",
            status=Registration.Status.WAITLISTED,
        )
        self.assertIn("promote: 1", run_tick())

    def test_tick_continues_after_step_error(self):
        with (
            mock.patch(
                "registrations.services.release_quotas", side_effect=RuntimeError("x")
            ),
            mock.patch(
                "mailing.send.retry_pending", return_value=0
            ) as retry,
            self.assertLogs("common.management.commands.tick", "ERROR"),
        ):
            with self.assertRaises(CommandError):
                run_tick()
        retry.assert_called_once()


class SeedDemoTests(TestCase):
    @override_settings(DEBUG=True)
    def test_seed_demo_is_idempotent(self):
        def counts():
            from events.models import InviteCode, Question

            return tuple(
                m.objects.count()
                for m in (Organizer, GroupGrant, Event, Quota, Question, InviteCode)
            )

        call_command("seed_demo", stdout=StringIO())
        first = counts()
        self.assertEqual(first[2:], (1, 3, 1, 2))
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(counts(), first)

    @override_settings(DEBUG=True)
    def test_seed_demo_adds_memberships_and_registrations_idempotently(self):
        from accounts.testing import make_user
        from events.models import TeamMember
        from organizers.models import OrganizerAdmin

        admin = make_user(username="admin-demo")
        demo = make_user(username="demo")
        out = StringIO()
        call_command("seed_demo", stdout=out)
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertTrue(
            OrganizerAdmin.objects.filter(organizer=event.organizer, user=admin).exists()
        )
        self.assertTrue(TeamMember.objects.filter(event=event, user=demo).exists())
        statuses = sorted(event.registrations.values_list("status", flat=True))
        self.assertEqual(statuses, ["confirmed", "pending", "waitlisted"])
        self.assertIn("log in once", out.getvalue())

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(OrganizerAdmin.objects.filter(user=admin).count(), 1)
        self.assertEqual(TeamMember.objects.filter(user=demo).count(), 1)
        self.assertEqual(event.registrations.count(), 3)

    @override_settings(DEBUG=True)
    def test_seed_demo_without_demo_users_still_works(self):
        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertEqual(event.team.count(), 0)
        self.assertEqual(event.registrations.count(), 3)

    @override_settings(DEBUG=False)
    def test_seed_demo_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
