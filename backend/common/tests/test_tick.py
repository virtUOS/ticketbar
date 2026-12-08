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
from organizers.models import LoginRule, Organizer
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
            "release_attendance",
            "promote",
            "request_attendance",
            "nudge_attendance",
            "reminders",
            "messages",
            "catch_up",
            "retention",
            "organizer_invitations",
            "uni_proofs",
            "retry_pending",
        )
        self.assertEqual(
            [line.split(":")[0] for line in first.splitlines()], list(steps)
        )
        for step in steps:
            self.assertIn(f"{step}: 0", first)
        self.assertEqual(run_tick(), first)

    def test_tick_deletes_expired_uni_proofs(self):
        from participants.proofs import store_login

        store_login("p" * 32, {"email": "a@uni.de"}, timezone.now() - timedelta(hours=1))
        self.assertIn("uni_proofs: 1", run_tick())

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
                for m in (Organizer, LoginRule, Event, Quota, Question, InviteCode)
            )

        call_command("seed_demo", stdout=StringIO())
        first = counts()
        self.assertEqual(first[2:], (2, 5, 1, 2))
        uni = Quota.objects.get(name="Uni-Angehörige")
        self.assertTrue(uni.uni_only and uni.uni_all_accounts)
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(counts(), first)

    @override_settings(DEBUG=True)
    def test_seed_demo_days(self):
        call_command("seed_demo", stdout=StringIO())
        call_command("seed_demo", stdout=StringIO())
        single = Event.objects.get(slug="design-thinking-basics")
        day = single.days.get()
        self.assertEqual((day.start_time.hour, day.duration_minutes), (14, 180))
        sprint = Event.objects.get(slug="design-sprint")
        days = list(sprint.days.all())
        self.assertEqual(len(days), 2)
        self.assertEqual((days[1].date - days[0].date).days, 1)
        self.assertEqual({(d.start_time.hour, d.duration_minutes) for d in days}, {(9, 450)})
        self.assertEqual(sprint.status, Event.Status.PUBLISHED)
        self.assertEqual(sprint.ics_sequence, 0)
        self.assertEqual(
            [q.seats for q in sprint.quotas.all()], [12]
        )

    @override_settings(DEBUG=True)
    def test_seed_demo_adds_memberships_and_registrations_idempotently(self):
        from accounts.testing import make_user
        from events.models import TeamMember
        from organizers.models import Membership

        admin = make_user(username="admin-demo")
        demo = make_user(username="demo")
        out = StringIO()
        call_command("seed_demo", stdout=out)
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertTrue(
            Membership.objects.filter(organizer=event.organizer, user=admin, role="admin").exists()
        )
        self.assertTrue(TeamMember.objects.filter(event=event, user=demo).exists())
        self.assertTrue(
            Membership.objects.filter(
                organizer=event.organizer, user=demo, role="member"
            ).exists()
        )
        statuses = sorted(event.registrations.values_list("status", flat=True))
        self.assertEqual(statuses, ["confirmed", "pending", "waitlisted"])
        self.assertIn("log in once", out.getvalue())

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Membership.objects.filter(user=admin, role="admin").count(), 1)
        self.assertEqual(TeamMember.objects.filter(user=demo).count(), 1)
        self.assertEqual(Membership.objects.filter(user=demo).count(), 1)
        self.assertEqual(event.registrations.count(), 3)

    @override_settings(DEBUG=True)
    def test_seed_demo_without_demo_users_still_works(self):
        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertEqual(event.team.count(), 0)
        self.assertEqual(event.registrations.count(), 3)

    @override_settings(DEBUG=True)
    def test_seed_demo_fills_both_languages_under_english(self):
        from django.utils import translation

        from events.models import Question
        from venues.models import Venue

        for _ in range(2):
            with translation.override("en"):
                call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertEqual(event.title_de, "Design Thinking Basics")
        self.assertEqual(event.title_en, "Design Thinking Basics")
        self.assertEqual(event.summary_de, "Einführung in Design Thinking.")
        self.assertEqual(event.summary_en, "Introduction to design thinking.")
        venue = Venue.objects.get()
        self.assertEqual((venue.name_de, venue.name_en), ("House of Innovation",) * 2)
        question = Question.objects.get()
        self.assertEqual((question.label_de, question.label_en), ("Ernährung", "Dietary requirements"))
        self.assertEqual(Event.objects.count(), 2)
        self.assertEqual(Quota.objects.count(), 5)

    @override_settings(DEBUG=True)
    def test_seed_demo_repairs_rows_seeded_only_in_english(self):
        from events.models import Question
        from venues.models import Venue

        call_command("seed_demo", stdout=StringIO())
        # The state the old seed left behind: German texts in the *_en columns.
        Event.objects.filter(slug="design-thinking-basics").update(
            title_de="", summary_de="", summary_en="Einführung in Design Thinking."
        )
        Venue.objects.update(name_de="")
        call_command("seed_demo", stdout=StringIO())
        event = Event.objects.get(slug="design-thinking-basics")
        self.assertEqual(event.title_de, "Design Thinking Basics")
        self.assertEqual(event.summary_de, "Einführung in Design Thinking.")
        self.assertEqual(Venue.objects.get().name_de, "House of Innovation")
        self.assertEqual(Question.objects.get().label_de, "Ernährung")
        self.assertEqual(
            (Venue.objects.count(), Event.objects.count(), Question.objects.count()), (1, 2, 1)
        )

    @override_settings(DEBUG=False)
    def test_seed_demo_refuses_without_debug(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
