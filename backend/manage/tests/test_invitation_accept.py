# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Organizer invitations behind the shared ``invitations/<token>/`` endpoints."""
from datetime import timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import transaction
from django.utils.timezone import now

from events.models import TeamInvitation
from events.testing import make_event, make_organizer
from manage.tests.base import ManageTestCase
from organizers import invitations as organizer_invitations
from organizers.models import Membership, OrganizerInvitation

INV = "/api/manage/invitations/"


class OrganizerInvitationSetup(ManageTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.hoi = make_organizer(name="HOI", slug="hoi", contact_email="hoi@example.org")
        self.admin = self.make_user(username="chef", email="chef@example.org")
        Membership.objects.create(organizer=self.hoi, user=self.admin, role="admin")
        self.other = self.make_user(username="otto", email="otto@example.org")

    def make_invitation(self, *, role="member", email="geheim@example.org", **kw):
        return OrganizerInvitation.objects.create(
            organizer=self.hoi, email=email, role=role, invited_by=self.admin, **kw
        )

    def accept_url(self, invitation):
        return f"{INV}{invitation.token}/accept/"

    def accept(self, user, invitation):
        return self.as_user(user).post(self.accept_url(invitation), {}, format="json")


class InfoTests(OrganizerInvitationSetup):
    def test_info_organizer_kind(self):
        invitation = self.make_invitation(role="editor")
        resp = self.client_for(None, csrf=False).get(f"{INV}{invitation.token}/")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            {"kind": "organizer", "organizer": "HOI", "role": "editor",
             "expired": False, "accepted": False},
        )
        body = resp.content.decode()
        self.assertNotIn("geheim", body)
        self.assertNotIn(invitation.token, body)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_info_organizer_states(self):
        expired = self.make_invitation(expires_at=now() - timedelta(days=1))
        done = self.make_invitation(email="b@example.org", accepted_at=now(), accepted_by=self.other)
        client = self.client_for(None, csrf=False)
        self.assertTrue(client.get(f"{INV}{expired.token}/").json()["expired"])
        self.assertTrue(client.get(f"{INV}{done.token}/").json()["accepted"])

    def test_info_team_has_kind(self):
        event = make_event(self.hoi, title="Sommerfest")
        invitation = TeamInvitation.objects.create(
            event=event, email="a@example.org", invited_by=self.admin
        )
        resp = self.client_for(None, csrf=False).get(f"{INV}{invitation.token}/")
        self.assertEqual(resp.json()["kind"], "team")
        self.assertEqual(resp.json()["event_title"], "Sommerfest")

    def test_info_unknown_404(self):
        resp = self.client_for(None, csrf=False).get(f"{INV}unbekannt/")
        self.assertEqual(resp.status_code, 404)


class AcceptTests(OrganizerInvitationSetup):
    def test_accept_creates_membership(self):
        invitation = self.make_invitation(role="editor")
        resp = self.accept(self.other, invitation)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"kind": "organizer", "organizer": "hoi"})
        membership = Membership.objects.get(organizer=self.hoi, user=self.other)
        self.assertEqual(membership.role, "editor")
        self.assertEqual(membership.added_by, self.admin)
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.accepted_at)
        self.assertEqual(invitation.accepted_by, self.other)
        self.assertEqual(invitation.accepted_email, "otto@example.org")

    def test_accept_never_downgrades(self):
        invitation = self.make_invitation(role="member")
        self.assertEqual(self.accept(self.admin, invitation).status_code, 200)
        self.assertEqual(Membership.objects.get(user=self.admin).role, "admin")
        Membership.objects.create(organizer=self.hoi, user=self.other, role="member")
        invitation = self.make_invitation(role="editor", email="x@example.org")
        self.assertEqual(self.accept(self.other, invitation).status_code, 200)
        self.assertEqual(Membership.objects.get(user=self.other).role, "editor")
        invitation = self.make_invitation(role="member", email="y@example.org")
        self.accept(self.other, invitation)
        self.assertEqual(Membership.objects.get(user=self.other).role, "editor")

    def test_accept_expired_410(self):
        invitation = self.make_invitation(expires_at=now() - timedelta(minutes=1))
        resp = self.accept(self.other, invitation)
        self.assertEqual(resp.status_code, 410)
        self.assertEqual(resp.json(), {"code": "invitation_expired"})
        self.assertFalse(Membership.objects.filter(user=self.other).exists())

    def test_accept_used_by_other_409(self):
        invitation = self.make_invitation(accepted_at=now(), accepted_by=self.admin)
        resp = self.accept(self.other, invitation)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "invitation_used"})
        self.assertFalse(Membership.objects.filter(user=self.other).exists())

    def test_accept_idempotent_same_user(self):
        invitation = self.make_invitation()
        self.assertEqual(self.accept(self.other, invitation).status_code, 200)
        accepted_at = OrganizerInvitation.objects.get().accepted_at
        resp = self.accept(self.other, invitation)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"kind": "organizer", "organizer": "hoi"})
        self.assertEqual(OrganizerInvitation.objects.get().accepted_at, accepted_at)
        self.assertEqual(Membership.objects.filter(user=self.other).count(), 1)

    def test_accept_local_account_403(self):
        invitation = self.make_invitation()
        local = get_user_model().objects.create(username="lokal", email="l@example.org")
        self.assertEqual(self.accept(local, invitation).status_code, 403)
        self.assertEqual(self.accept(None, invitation).status_code, 403)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_accept_is_post_only(self):
        invitation = self.make_invitation()
        resp = self.as_user(self.other).get(self.accept_url(invitation))
        self.assertEqual(resp.status_code, 405)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_accept_team_response_has_kind(self):
        event = make_event(self.hoi, title="E")
        invitation = TeamInvitation.objects.create(
            event=event, email="a@example.org", invited_by=self.admin
        )
        resp = self.accept(self.other, invitation)
        self.assertEqual(resp.json(), {"kind": "team", "event_id": event.pk})


class WithdrawnDuringAcceptTests(OrganizerInvitationSetup):
    def test_accept_of_deleted_invitation_raises_gone(self):
        invitation = self.make_invitation()
        pk = invitation.pk
        invitation.delete()
        with transaction.atomic(), self.assertRaises(organizer_invitations.InvitationGone):
            organizer_invitations.accept(pk, self.other)

    def test_withdrawn_between_lookup_and_lock_is_404(self):
        invitation = self.make_invitation()
        with mock.patch.object(
            organizer_invitations, "accept", side_effect=organizer_invitations.InvitationGone
        ):
            resp = self.accept(self.other, invitation)
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(Membership.objects.filter(user=self.other).exists())
