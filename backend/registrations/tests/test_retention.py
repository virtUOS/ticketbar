# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from events.models import EventStats, InviteCode, TeamInvitation
from events.testing import make_event, make_organizer, make_quota
from mailing.models import SentMail
from manage.tests.base import ManageTestCase
from organizers.models import Membership
from program.models import Contributor, Item
from registrations import retention
from registrations.models import Message, Registration, TimelineEntry


def ended_event(days_ago, **org):
    now = timezone.now()
    event = make_event(
        make_organizer(**org),
        starts_at=now - timedelta(days=days_ago, hours=3),
        ends_at=now - timedelta(days=days_ago),
    )
    return event


def add_reg(event, email, status, *, companions=0, verified=False):
    return Registration.objects.create(
        event=event,
        quota=event.quotas.first(),
        email=email,
        name=email.split("@")[0],
        language="de",
        status=status,
        companions=companions,
        email_verified_at=timezone.now() if verified else None,
    )


class DueEventsTests(TestCase):
    def test_due_events_respects_organizer_days(self):
        now = timezone.now()
        due = ended_event(100, retention_days=90)
        ended_event(100, retention_days=180)  # default period not over yet
        ended_event(-5)  # not ended
        done = ended_event(400)
        done.personal_data_deleted_at = now
        done.save()
        self.assertEqual(list(retention.due_events(now)), [due])


class PurgeTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.event = ended_event(200)
        quota = make_quota(self.event)
        self.invite = InviteCode.objects.create(
            quota=quota, code="ABCDEF", kind="personal", email="x@example.org"
        )
        S = Registration.Status
        self.r1 = add_reg(self.event, "a@x.de", S.CONFIRMED, companions=2, verified=True)
        add_reg(self.event, "b@x.de", S.CONFIRMED)
        add_reg(self.event, "c@x.de", S.PENDING)
        self.r4 = add_reg(self.event, "d@x.de", S.CANCELLED)
        add_reg(self.event, "e@x.de", S.WAITLISTED)
        add_reg(self.event, "f@x.de", S.REJECTED)
        TimelineEntry.objects.create(registration=self.r4, kind="expired")
        TimelineEntry.objects.create(registration=self.r4, kind="expired")
        SentMail.objects.create(
            key="tl:1", registration=self.r1, recipient="a@x.de", subject="s", body_text="b"
        )
        self.invitation = TeamInvitation.objects.create(event=self.event, email="t@x.de")
        for key in (
            f"invite-code:{self.invite.pk}",
            f"invite-code:{self.invite.pk}:1",
            f"team-invite:{self.invitation.pk}",
            f"team-invite:{self.invitation.pk}:2",
        ):
            SentMail.objects.create(key=key, recipient="x@example.org", subject="s", body_text="b")

    def test_purge_writes_snapshot_then_deletes(self):
        stats = retention.purge_event(self.event, now=self.now)
        self.assertEqual(
            (
                stats.registrations_total, stats.seats_total, stats.companions_total,
                stats.verified_total, stats.confirmed, stats.pending, stats.waitlisted,
                stats.cancelled, stats.rejected, stats.expired,
            ),
            (6, 8, 2, 1, 2, 1, 1, 1, 1, 1),
        )
        self.assertFalse(Registration.objects.filter(event=self.event).exists())
        self.assertFalse(TimelineEntry.objects.exists())
        self.event.refresh_from_db()
        self.assertEqual(self.event.personal_data_deleted_at, self.now)
        self.assertEqual(self.event.stats, stats)

    def test_purge_deletes_messages(self):
        other = make_event()
        Message.objects.create(event=self.event, subject_de="S", body_de="B", audience="statuses")
        keep = Message.objects.create(event=other, subject_de="S", body_de="B", audience="statuses")
        retention.purge_event(self.event, now=self.now)
        self.assertEqual(list(Message.objects.all()), [keep])

    def test_purge_removes_unaccepted_items_and_clears_links(self):
        S = Item.Status
        for status in (S.SUBMITTED, S.REJECTED, S.WITHDRAWN, S.ACCEPTED):
            item = Item.objects.create(
                event=self.event, title=status, duration_minutes=30, status=status,
                submitted_by=self.r1, internal_note="secret",
            )
            Contributor.objects.create(
                item=item, name=f"Person {status}", registration=self.r1
            )
        team = Item.objects.create(
            event=self.event, title="Team", duration_minutes=30,
            status=S.ACCEPTED, internal_note="team note",
        )
        other = make_event()
        other_item = Item.objects.create(
            event=other, title="Other", duration_minutes=30,
            status=S.SUBMITTED, internal_note="keep",
        )

        retention.purge_event(self.event, now=self.now)

        self.assertEqual(
            sorted(Item.objects.filter(event=self.event).values_list("title", flat=True)),
            ["Team", "accepted"],
        )
        for item in Item.objects.filter(event=self.event):
            self.assertEqual(item.internal_note, "")
            self.assertIsNone(item.submitted_by)
        self.assertEqual(
            list(
                Contributor.objects.filter(item__event=self.event).values_list(
                    "name", "registration"
                )
            ),
            [("Person accepted", None)],
        )
        team.refresh_from_db()
        self.assertEqual(team.internal_note, "")
        other_item.refresh_from_db()
        self.assertEqual(other_item.internal_note, "keep")

    def test_purge_is_idempotent(self):
        first = retention.purge_event(self.event, now=self.now)
        again = retention.purge_event(self.event, now=self.now + timedelta(days=1))
        self.assertEqual(again.pk, first.pk)
        self.assertEqual(again.registrations_total, 6)
        self.assertEqual(EventStats.objects.count(), 1)
        self.event.refresh_from_db()
        self.assertEqual(self.event.personal_data_deleted_at, self.now)

    def test_purge_removes_sent_mails_and_invitations_and_code_emails(self):
        other = make_event()
        other_code = InviteCode.objects.create(
            quota=other.quotas.first(), code="ZZZZZZ", kind="personal", email="o@x.de"
        )
        other_inv = TeamInvitation.objects.create(event=other, email="o@x.de")
        keep = [f"invite-code:{other_code.pk}", f"team-invite:{other_inv.pk}"]
        for key in keep:
            SentMail.objects.create(key=key, recipient="o@x.de", subject="s", body_text="b")
        retention.purge_event(self.event, now=self.now)
        self.assertEqual(sorted(SentMail.objects.values_list("key", flat=True)), sorted(keep))
        self.assertFalse(TeamInvitation.objects.filter(event=self.event).exists())
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.email, "")

    def test_run_isolates_failures_per_event(self):
        second = ended_event(200)
        real = retention.purge_event

        def flaky(event, *, now):
            if event.pk == self.event.pk:
                raise RuntimeError("boom")
            return real(event, now=now)

        with (
            mock.patch("registrations.retention.purge_event", side_effect=flaky),
            self.assertLogs("registrations.retention", "ERROR"),
        ):
            self.assertEqual(retention.run(self.now), 1)
        second.refresh_from_db()
        self.assertIsNotNone(second.personal_data_deleted_at)
        self.event.refresh_from_db()
        self.assertIsNone(self.event.personal_data_deleted_at)

    def test_run_counts_purged_events(self):
        self.assertEqual(retention.run(self.now), 1)
        self.assertEqual(retention.run(self.now), 0)

    def test_tick_runs_retention_step(self):
        out = StringIO()
        call_command("tick", stdout=out)
        self.assertIn("retention: 1", out.getvalue())
        self.assertTrue(EventStats.objects.filter(event=self.event).exists())


class ApiTests(ManageTestCase):
    def setUp(self):
        self.org = make_organizer(slug="hoi")
        self.admin = self.make_user()
        Membership.objects.create(organizer=self.org, user=self.admin, role="admin")

    def test_retention_days_validation(self):
        client = self.as_user(self.admin)
        for bad in (29, 3651):
            resp = client.patch(
                "/api/manage/organizers/hoi/", {"retention_days": bad}, format="json"
            )
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["code"], "invalid")
            self.assertIn("retention_days", resp.json()["fields"])
        resp = client.patch(
            "/api/manage/organizers/hoi/", {"retention_days": 30}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["retention_days"], 30)
        self.org.refresh_from_db()
        self.assertEqual(self.org.retention_days, 30)

    def test_event_serializer_exposes_deleted_at(self):
        event = ended_event(1)
        event.organizer = self.org
        event.save()
        client = self.as_user(self.admin)
        self.assertIsNone(
            client.get(f"/api/manage/events/{event.pk}/").json()["personal_data_deleted_at"]
        )
        retention.purge_event(event, now=timezone.now())
        resp = client.get(f"/api/manage/events/{event.pk}/")
        self.assertIsNotNone(resp.json()["personal_data_deleted_at"])
