# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.utils.timezone import now

from events.models import Event, TeamInvitation, TeamMember
from events.testing import make_event, make_organizer
from mailing.models import SentMail
from manage.tests.base import ManageTestCase
from organizers.models import Membership

BASE = "/api/manage/events/"
INV = "/api/manage/invitations/"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    TICKETBAR_PUBLIC_BASE_URL="https://tickets.example.org",
)
class TeamSetup(ManageTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.hoi = make_organizer(name="HOI", slug="hoi", contact_email="hoi@example.org")
        self.event = make_event(self.hoi, title="Sommerfest")
        self.admin = self.make_user(username="chef", email="chef@example.org")
        Membership.objects.create(organizer=self.hoi, user=self.admin, role="admin")
        self.member = self.make_user(
            username="mia", first_name="Mia", last_name="Meier",
            email="mia@example.org", language="de",
        )
        TeamMember.objects.create(event=self.event, user=self.member)
        self.other = self.make_user(
            username="otto", first_name="Otto", last_name="Ost", email="otto@example.org"
        )

    def team_url(self, event=None):
        return f"{BASE}{(event or self.event).pk}/team/"

    def invite(self, email="neu@example.org", *, by=None, event=None):
        return self.as_user(by or self.member).post(
            self.team_url(event), {"email": email}, format="json"
        )

    def make_invitation(self, *, email="neu@example.org", event=None, **kw):
        return TeamInvitation.objects.create(
            event=event or self.event, email=email, invited_by=self.member, **kw
        )


class TeamListTests(TeamSetup):
    def test_list_members_and_open_invitations(self):
        open_inv = self.make_invitation(email="a@example.org")
        self.make_invitation(email="old@example.org", expires_at=now() - timedelta(days=1))
        self.make_invitation(
            email="done@example.org", accepted_at=now(), accepted_by=self.other
        )
        resp = self.as_user(self.member).get(self.team_url())
        self.assertEqual(resp.status_code, 200)
        # The viewer's own entry is never masked.
        self.assertEqual(
            resp.json()["members"],
            [{"user_id": self.member.pk, "name": "Mia Meier", "email": "mia@example.org"}],
        )
        invitations = resp.json()["invitations"]
        self.assertEqual([i["id"] for i in invitations], [open_inv.pk])
        self.assertEqual(set(invitations[0]), {"id", "email", "expires_at"})
        self.assertNotIn(open_inv.token, resp.content.decode())

    def test_rights(self):
        self.assertEqual(self.as_user(None).get(self.team_url()).status_code, 403)
        resp = self.as_user(self.other).get(self.team_url())
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(self.as_user(self.admin).get(self.team_url()).status_code, 200)
        resp = self.as_user(self.other).post(
            self.team_url(), {"user_id": self.other.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 404)
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())


class MemberMaskingTests(TeamSetup):
    def setUp(self):
        super().setUp()
        self.mailname = self.make_user(username="karl@example.org", email="karl@example.org")
        TeamMember.objects.create(event=self.event, user=self.other)
        TeamMember.objects.create(event=self.event, user=self.mailname)

    def members(self, viewer):
        resp = self.as_user(viewer).get(self.team_url())
        return {m["user_id"]: m for m in resp.json()["members"]}

    def test_team_member_sees_others_masked(self):
        members = self.members(self.member)
        self.assertEqual(members[self.member.pk]["email"], "mia@example.org")
        self.assertEqual(members[self.other.pk]["email"], "o***@example.org")
        self.assertEqual(
            members[self.mailname.pk], {"user_id": self.mailname.pk,
                                        "name": "k***@example.org", "email": "k***@example.org"}
        )

    def test_admins_see_everything(self):
        sysadmin = self.make_user(is_staff=True)
        for viewer in (self.admin, sysadmin):
            members = self.members(viewer)
            self.assertEqual(members[self.other.pk]["email"], "otto@example.org")
            self.assertEqual(members[self.mailname.pk]["name"], "karl@example.org")

    def test_add_response_masked_for_team_member(self):
        new = self.make_user(username="nina", email="nina@example.org")
        resp = self.as_user(self.member).post(self.team_url(), {"user_id": new.pk}, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["email"], "n***@example.org")


class AddMemberTests(TeamSetup):
    def test_add_by_user_id(self):
        resp = self.as_user(self.admin).post(
            self.team_url(), {"user_id": self.other.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            resp.json(), {"user_id": self.other.pk, "name": "Otto Ost", "email": "otto@example.org"}
        )
        self.assertTrue(TeamMember.objects.filter(event=self.event, user=self.other).exists())
        self.assertEqual(mail.outbox, [])

    def test_add_by_user_id_invalid(self):
        no_subject = get_user_model().objects.create(username="lokal", email="l@x.de")
        inactive = self.make_user(is_active=False)
        client = self.as_user(self.member)
        for value in (no_subject.pk, inactive.pk, 999999, "abc", None):
            resp = client.post(self.team_url(), {"user_id": value}, format="json")
            self.assertEqual(resp.status_code, 400, value)
            self.assertEqual(
                resp.json(), {"code": "invalid", "fields": {"user_id": ["invalid"]}}, value
            )

    def test_add_duplicate(self):
        resp = self.as_user(self.admin).post(
            self.team_url(), {"user_id": self.member.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"user_id": ["duplicate"]}})

    def test_needs_exactly_one_of_user_id_or_email(self):
        client = self.as_user(self.member)
        for body in ({}, {"user_id": self.other.pk, "email": "x@example.org"}):
            resp = client.post(self.team_url(), body, format="json")
            self.assertEqual(resp.status_code, 400)
            self.assertEqual(resp.json()["code"], "invalid")
        resp = client.post(self.team_url(), {"email": "kein-mail"}, format="json")
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"email": ["invalid"]}})

    def test_locked_and_cancelled_events_are_read_only(self):
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        resp = self.as_user(self.member).post(
            self.team_url(), {"user_id": self.other.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "event_locked"})
        self.assertEqual(self.as_user(self.member).get(self.team_url()).status_code, 200)
        # Admins may still change the team of a locked event.
        resp = self.as_user(self.admin).post(
            self.team_url(), {"user_id": self.other.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201)

        Event.objects.filter(pk=self.event.pk).update(
            locked_by_admin=False, status=Event.Status.CANCELLED
        )
        resp = self.invite()
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "event_cancelled"})

    def test_write_requires_csrf(self):
        client = self.client_for(self.member, csrf=False)
        resp = client.post(self.team_url(), {"user_id": self.other.pk}, format="json")
        self.assertEqual(resp.status_code, 403)


class InviteTests(TeamSetup):
    def test_invite_by_email_sends_mail(self):
        resp = self.invite("  Neu@Example.ORG ")
        self.assertEqual(resp.status_code, 201)
        invitation = TeamInvitation.objects.get()
        self.assertEqual(resp.json()["id"], invitation.pk)
        self.assertEqual(resp.json()["email"], "neu@example.org")
        self.assertNotIn(invitation.token, resp.content.decode())
        self.assertEqual(invitation.email, "neu@example.org")
        self.assertEqual(invitation.invited_by, self.member)
        self.assertGreaterEqual(len(invitation.token), 40)
        self.assertAlmostEqual(
            invitation.expires_at, invitation.created_at + timedelta(days=14),
            delta=timedelta(seconds=5),
        )

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["neu@example.org"])
        self.assertEqual(message.reply_to, ["mia@example.org"])
        self.assertEqual(message.subject, "Einladung ins Team: Sommerfest")
        self.assertIn(f"https://tickets.example.org/einladung/{invitation.token}", message.body)
        self.assertIn("Sommerfest", message.body)
        self.assertIn("HOI", message.body)
        self.assertIn("Mia Meier", message.body)
        self.assertTrue(SentMail.objects.filter(key=f"team-invite:{invitation.pk}").exists())

    def test_invitation_mail_in_inviters_language(self):
        self.member.language = "en"
        self.member.save()
        self.invite()
        self.assertEqual(mail.outbox[0].subject, "Team invitation: Sommerfest")
        self.assertIn("Mia Meier", mail.outbox[0].body)

    def test_language_falls_back_to_german_and_reply_to_to_contact(self):
        self.member.language = ""
        self.member.email = ""
        self.member.save()
        self.invite()
        self.assertEqual(mail.outbox[0].subject, "Einladung ins Team: Sommerfest")
        self.assertEqual(mail.outbox[0].reply_to, ["hoi@example.org"])

    def test_existing_user_email_is_invited_not_added(self):
        resp = self.invite("otto@example.org")
        self.assertEqual(resp.status_code, 201)
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())
        self.assertEqual(len(mail.outbox), 1)

    def test_open_invitation_is_reused_and_resent(self):
        self.invite()
        first = TeamInvitation.objects.get()
        resp = self.invite("NEU@example.org", by=self.admin)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], first.pk)
        self.assertEqual(TeamInvitation.objects.count(), 1)
        first.refresh_from_db()
        self.assertEqual(first.resent_count, 1)
        self.assertEqual(first.invited_by, self.admin)
        self.assertEqual(len(mail.outbox), 2)
        self.assertTrue(SentMail.objects.filter(key=f"team-invite:{first.pk}:1").exists())
        self.invite()
        self.assertEqual(len(mail.outbox), 3)
        self.assertTrue(SentMail.objects.filter(key=f"team-invite:{first.pk}:2").exists())

    def test_expired_invitation_is_not_reused(self):
        old = self.make_invitation(expires_at=now() - timedelta(days=1))
        resp = self.invite()
        self.assertEqual(resp.status_code, 201)
        self.assertNotEqual(resp.json()["id"], old.pk)

    def test_delete_invitation(self):
        invitation = self.make_invitation()
        other_event = make_event(self.hoi)
        foreign = self.make_invitation(event=other_event)
        client = self.as_user(self.member)
        url = f"{self.team_url()}invitations/"
        self.assertEqual(client.delete(f"{url}{foreign.pk}/").status_code, 404)
        self.assertEqual(client.delete(f"{url}{invitation.pk}/").status_code, 204)
        self.assertFalse(TeamInvitation.objects.filter(pk=invitation.pk).exists())
        self.assertEqual(client.delete(f"{url}{invitation.pk}/").status_code, 404)


class RemoveMemberTests(TeamSetup):
    def test_remove_member(self):
        TeamMember.objects.create(event=self.event, user=self.other)
        resp = self.as_user(self.member).delete(f"{self.team_url()}{self.other.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())
        resp = self.as_user(self.member).delete(f"{self.team_url()}{self.other.pk}/")
        self.assertEqual(resp.status_code, 404)

    def test_removal_deletes_open_invitations_of_removed_member(self):
        TeamMember.objects.create(event=self.event, user=self.other)
        mine = TeamInvitation.objects.create(event=self.event, email="a@x.de", invited_by=self.other)
        accepted = TeamInvitation.objects.create(
            event=self.event, email="b@x.de", invited_by=self.other,
            accepted_at=now(), accepted_by=self.admin,
        )
        elsewhere = TeamInvitation.objects.create(
            event=make_event(self.hoi), email="c@x.de", invited_by=self.other
        )
        theirs = self.make_invitation(email="d@x.de")
        resp = self.as_user(self.member).delete(f"{self.team_url()}{self.other.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(
            set(TeamInvitation.objects.values_list("pk", flat=True)),
            {accepted.pk, elsewhere.pk, theirs.pk},
        )
        self.assertFalse(TeamInvitation.objects.filter(pk=mine.pk).exists())

    def test_last_member_409(self):
        resp = self.as_user(self.member).delete(f"{self.team_url()}{self.member.pk}/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "last_member"})
        self.assertTrue(TeamMember.objects.filter(user=self.member).exists())

        resp = self.as_user(self.admin).delete(f"{self.team_url()}{self.member.pk}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(self.event.team.exists())

    def test_last_member_removable_by_system_admin(self):
        sysadmin = self.make_user(is_staff=True)
        resp = self.as_user(sysadmin).delete(f"{self.team_url()}{self.member.pk}/")
        self.assertEqual(resp.status_code, 204)


class AcceptTests(TeamSetup):
    def accept_url(self, invitation):
        return f"{INV}{invitation.token}/accept/"

    def test_accept_requires_login(self):
        invitation = self.make_invitation()
        resp = self.as_user(None).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 403)
        no_subject = get_user_model().objects.create(username="lokal", email="neu@example.org")
        resp = self.as_user(no_subject).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 403)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_accept_creates_membership(self):
        invitation = self.make_invitation(email="other-address@example.org")
        resp = self.as_user(self.other).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"kind": "team", "event_id": self.event.pk})
        self.assertTrue(TeamMember.objects.filter(event=self.event, user=self.other).exists())
        invitation.refresh_from_db()
        self.assertIsNotNone(invitation.accepted_at)
        self.assertEqual(invitation.accepted_by, self.other)
        self.assertEqual(invitation.accepted_email, "otto@example.org")
        # Now a team member: may manage the event.
        self.assertEqual(self.as_user(self.other).get(self.team_url()).status_code, 200)

    def test_accept_expired_410(self):
        invitation = self.make_invitation(expires_at=now() - timedelta(minutes=1))
        resp = self.as_user(self.other).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 410)
        self.assertEqual(resp.json(), {"code": "invitation_expired"})
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())

    def test_accept_idempotent_same_user(self):
        invitation = self.make_invitation()
        client = self.as_user(self.other)
        self.assertEqual(client.post(self.accept_url(invitation), {}, format="json").status_code, 200)
        accepted_at = TeamInvitation.objects.get().accepted_at
        resp = client.post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), {"kind": "team", "event_id": self.event.pk})
        self.assertEqual(TeamMember.objects.filter(user=self.other).count(), 1)
        self.assertEqual(TeamInvitation.objects.get().accepted_at, accepted_at)

    def test_accept_again_does_not_rejoin_after_removal(self):
        invitation = self.make_invitation()
        client = self.as_user(self.other)
        client.post(self.accept_url(invitation), {}, format="json")
        TeamMember.objects.filter(user=self.other).delete()
        resp = client.post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())

    def test_accepted_by_other_user_409(self):
        invitation = self.make_invitation(accepted_at=now(), accepted_by=self.admin)
        resp = self.as_user(self.other).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "invitation_used"})

    def test_accept_unknown_token_404(self):
        resp = self.as_user(self.other).post(f"{INV}unbekannt/accept/", {}, format="json")
        self.assertEqual(resp.status_code, 404)

    def test_accept_into_locked_event(self):
        Event.objects.filter(pk=self.event.pk).update(locked_by_admin=True)
        invitation = self.make_invitation()
        resp = self.as_user(self.other).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(TeamMember.objects.filter(user=self.other).exists())

    def test_accept_into_cancelled_event_409(self):
        Event.objects.filter(pk=self.event.pk).update(status=Event.Status.CANCELLED)
        invitation = self.make_invitation()
        resp = self.as_user(self.other).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "event_cancelled"})
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_accept_when_already_member(self):
        invitation = self.make_invitation()
        resp = self.as_user(self.member).post(self.accept_url(invitation), {}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(TeamMember.objects.filter(user=self.member).count(), 1)

    def test_accept_requires_csrf(self):
        invitation = self.make_invitation()
        client = self.client_for(self.other, csrf=False)
        self.assertEqual(client.post(self.accept_url(invitation), {}, format="json").status_code, 403)


class InvitationInfoTests(TeamSetup):
    def info_url(self, invitation):
        return f"{INV}{invitation.token}/"

    def test_get_invitation_is_readonly(self):
        invitation = self.make_invitation(email="geheim@example.org")
        client = self.client_for(None, csrf=False)
        resp = client.get(self.info_url(invitation))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(),
            {"kind": "team", "event_title": "Sommerfest", "organizer": "HOI", "expired": False, "accepted": False},
        )
        self.assertNotIn("geheim", resp.content.decode())
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)
        self.assertFalse(TeamMember.objects.filter(user=self.other).exists())
        # A logged-in visitor does not accept by looking.
        self.as_user(self.other).get(self.info_url(invitation))
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)
        self.assertEqual(self.client_for(None).post(self.info_url(invitation)).status_code, 405)

    def test_get_invitation_states(self):
        expired = self.make_invitation(expires_at=now() - timedelta(days=1))
        accepted = self.make_invitation(
            email="b@example.org", accepted_at=now(), accepted_by=self.other
        )
        client = self.client_for(None, csrf=False)
        self.assertTrue(client.get(self.info_url(expired)).json()["expired"])
        self.assertTrue(client.get(self.info_url(accepted)).json()["accepted"])
        resp = client.get(f"{INV}unbekannt/")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.json(), {"code": "not_found"})

    @override_settings(TICKETBAR_THROTTLE_READ="2/hour")
    def test_get_invitation_is_throttled(self):
        invitation = self.make_invitation()
        client = self.client_for(None, csrf=False)
        codes = [client.get(self.info_url(invitation)).status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])
