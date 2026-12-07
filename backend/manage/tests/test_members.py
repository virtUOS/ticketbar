# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Members of an organizer and invitations to join it."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core import mail
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.utils.timezone import now
from rest_framework.exceptions import NotFound

from accounts.testing import make_user
from events.models import TeamMember
from events.testing import make_event, make_organizer
from mailing.models import SentMail
from manage.permissions import get_organizer_for_member
from manage.tests.base import ManageTestCase
from organizers.models import LoginRule, Membership, Organizer, OrganizerInvitation

ORG = "/api/manage/organizers/"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    TICKETBAR_PUBLIC_BASE_URL="https://tickets.example.org",
)
class MembersSetup(ManageTestCase):
    def setUp(self):
        self.hoi = make_organizer(name="HOI", slug="hoi", contact_email="hoi@example.org")
        self.km = make_organizer(name="KM", slug="km")
        self.sysadmin = self.make_user(username="root", is_staff=True)
        self.admin = self.make_user(
            username="chef", first_name="Hanna", last_name="Admin",
            email="chef@example.org", language="de",
        )
        Membership.objects.create(organizer=self.hoi, user=self.admin, role="admin")
        self.editor = self.make_user(
            username="eddi", first_name="Eddi", last_name="Editor", email="eddi@example.org"
        )
        Membership.objects.create(organizer=self.hoi, user=self.editor, role="editor")
        self.member = self.make_user(
            username="mia", first_name="Mia", last_name="Meier",
            email="mia@example.org", language="de",
        )
        Membership.objects.create(
            organizer=self.hoi, user=self.member, role="member", added_by=self.admin
        )
        self.km_admin = self.make_user(username="kmchef")
        Membership.objects.create(organizer=self.km, user=self.km_admin, role="admin")
        # May create events via a group grant, but is no member.
        self.creator = self.make_user(username="grant", claims={"groups": ["hoi/orga"]})
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["hoi/orga"])
        self.other = self.make_user(
            username="otto", first_name="Otto", last_name="Ost", email="otto@example.org"
        )

    def url(self, slug="hoi"):
        return f"{ORG}{slug}/members/"

    def member_url(self, user, slug="hoi"):
        return f"{ORG}{slug}/members/{user.pk}/"

    def inv_url(self, invitation, suffix=""):
        return f"{ORG}{invitation.organizer.slug}/invitations/{invitation.pk}/{suffix}"

    def make_invitation(self, *, email="neu@example.org", by=None, role="member", **kw):
        return OrganizerInvitation.objects.create(
            organizer=kw.pop("organizer", self.hoi),
            email=email,
            role=role,
            invited_by=by or self.member,
            **kw,
        )

    def post(self, data, *, by):
        return self.as_user(by).post(self.url(), data, format="json")


class VisibilityTests(MembersSetup):
    def test_list_requires_membership(self):
        resp = self.as_user(self.creator).get(self.url())
        self.assertEqual(resp.status_code, 404)
        resp = self.as_user(self.km_admin).get(self.url())
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(self.as_user(None).get(self.url()).status_code, 403)
        resp = self.as_user(self.sysadmin).get(self.url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["my_role"], "admin")

    def test_system_admin_with_lower_membership_sees_admin_role(self):
        Membership.objects.create(organizer=self.hoi, user=self.sysadmin, role="member")
        resp = self.as_user(self.sysadmin).get(self.url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["my_role"], "admin")

    def test_list_for_admin(self):
        open_inv = self.make_invitation(email="a@example.org")
        self.make_invitation(email="old@example.org", expires_at=now() - timedelta(days=1))
        self.make_invitation(email="done@example.org", accepted_at=now(), accepted_by=self.other)
        resp = self.as_user(self.admin).get(self.url())
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["my_role"], "admin")
        # Ordered by last name, first name, username.
        self.assertEqual(
            [m["user_id"] for m in body["members"]],
            [self.admin.pk, self.editor.pk, self.member.pk],
        )
        mia = body["members"][2]
        self.assertEqual(
            {k: v for k, v in mia.items() if k != "added_at"},
            {
                "user_id": self.member.pk,
                "name": "Mia Meier",
                "email": "mia@example.org",
                "role": "member",
                "added_by": "Hanna Admin",
                "is_self": False,
            },
        )
        self.assertIn("added_at", mia)
        self.assertTrue(body["members"][0]["is_self"])
        self.assertIsNone(body["members"][0]["added_by"])
        self.assertEqual([i["id"] for i in body["invitations"]], [open_inv.pk])
        inv = body["invitations"][0]
        self.assertEqual(
            set(inv), {"id", "email", "role", "invited_by", "created_at", "expires_at", "can_manage"}
        )
        self.assertEqual(inv["email"], "a@example.org")
        self.assertEqual(inv["invited_by"], "Mia Meier")
        self.assertTrue(inv["can_manage"])
        self.assertNotIn(open_inv.token, resp.content.decode())

    def test_list_masks_for_non_admins(self):
        own = self.make_invitation(email="eigen@example.org", by=self.editor)
        foreign = self.make_invitation(email="fremd@example.org", by=self.member)
        resp = self.as_user(self.editor).get(self.url())
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["my_role"], "editor")
        members = {m["user_id"]: m for m in body["members"]}
        self.assertEqual(members[self.editor.pk]["email"], "eddi@example.org")
        self.assertTrue(members[self.editor.pk]["is_self"])
        self.assertEqual(members[self.member.pk]["email"], "m***@example.org")
        self.assertEqual(members[self.admin.pk]["email"], "c***@example.org")
        invitations = {i["id"]: i for i in body["invitations"]}
        self.assertEqual(invitations[own.pk]["email"], "eigen@example.org")
        self.assertTrue(invitations[own.pk]["can_manage"])
        self.assertEqual(invitations[foreign.pk]["email"], "f***@example.org")
        self.assertFalse(invitations[foreign.pk]["can_manage"])
        for address in ("mia@example.org", "chef@example.org", "fremd@example.org"):
            self.assertNotIn(address, resp.content.decode())

    def test_list_masks_added_by_address(self):
        # A user without a name is shown by username, which may be an address.
        adder = self.make_user(username="anna@example.org", email="anna@example.org")
        Membership.objects.create(organizer=self.hoi, user=adder, role="admin")
        self.member.organizer_memberships.update(added_by=adder)
        self.make_invitation(email="x@example.org", by=adder)
        resp = self.as_user(self.editor).get(self.url())
        members = {m["user_id"]: m for m in resp.json()["members"]}
        self.assertEqual(members[self.member.pk]["added_by"], "a***@example.org")
        self.assertEqual(members[adder.pk]["name"], "a***@example.org")
        self.assertEqual(resp.json()["invitations"][0]["invited_by"], "a***@example.org")
        self.assertNotIn("anna@example.org", resp.content.decode())
        # Admins see it in full.
        resp = self.as_user(self.admin).get(self.url())
        members = {m["user_id"]: m for m in resp.json()["members"]}
        self.assertEqual(members[self.member.pk]["added_by"], "anna@example.org")
        self.assertEqual(resp.json()["invitations"][0]["invited_by"], "anna@example.org")


class GetOrganizerForMemberTests(TestCase):
    def setUp(self):
        self.hoi = make_organizer(slug="hoi")
        self.km = make_organizer(slug="km")
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["g"])

    def test_invisible_is_404(self):
        u = make_user()
        Membership.objects.create(organizer=self.km, user=u, role="admin")
        with self.assertRaises(NotFound):
            get_organizer_for_member(u, "hoi")
        with self.assertRaises(NotFound):
            get_organizer_for_member(AnonymousUser(), "hoi")
        with self.assertRaises(NotFound):
            get_organizer_for_member(u, "missing")

    def test_visible_only_via_login_rule_is_404(self):
        with self.assertRaises(NotFound):
            get_organizer_for_member(make_user(claims={"groups": ["g"]}), "hoi")

    def test_returns_organizer_and_role(self):
        for role in ("member", "editor", "admin"):
            with self.subTest(role=role):
                u = make_user()
                Membership.objects.create(organizer=self.hoi, user=u, role=role)
                self.assertEqual(get_organizer_for_member(u, "hoi"), (self.hoi, role))

    def test_system_admin_counts_as_admin(self):
        sysadmin = make_user(is_staff=True)
        self.assertEqual(get_organizer_for_member(sysadmin, "km"), (self.km, "admin"))


class AddTests(MembersSetup):
    def test_admin_adds_with_any_role(self):
        for role in ("member", "admin"):
            with self.subTest(role=role):
                user = self.make_user()
                resp = self.post({"user_id": user.pk, "role": role}, by=self.admin)
                self.assertEqual(resp.status_code, 201)
                body = resp.json()
                self.assertEqual(body["user_id"], user.pk)
                self.assertEqual(body["role"], role)
                self.assertEqual(body["added_by"], "Hanna Admin")
                self.assertFalse(body["is_self"])
                m = Membership.objects.get(organizer=self.hoi, user=user)
                self.assertEqual((m.role, m.added_by), (role, self.admin))

    def test_system_admin_with_member_membership_acts_as_admin(self):
        Membership.objects.create(organizer=self.hoi, user=self.sysadmin, role="member")
        resp = self.post({"user_id": self.other.pk, "role": "admin"}, by=self.sysadmin)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["email"], "otto@example.org")

    def test_member_adds_member(self):
        resp = self.post({"user_id": self.other.pk}, by=self.member)
        self.assertEqual(resp.status_code, 201)
        body = resp.json()
        self.assertEqual(body["role"], "member")
        # Adding by id never reveals the address.
        self.assertEqual(body["email"], "o***@example.org")
        self.assertEqual(body["added_by"], "Mia Meier")
        m = Membership.objects.get(organizer=self.hoi, user=self.other)
        self.assertEqual((m.role, m.added_by), ("member", self.member))

    def test_member_cannot_escalate(self):
        for by in (self.member, self.editor):
            with self.subTest(by=by.username):
                resp = self.post({"user_id": self.other.pk, "role": "admin"}, by=by)
                self.assertEqual(resp.status_code, 403)
                resp = self.post({"email": "x@example.org", "role": "admin"}, by=by)
                self.assertEqual(resp.status_code, 400)
                resp = self.as_user(by).patch(
                    self.member_url(by), {"role": "admin"}, format="json"
                )
                self.assertEqual(resp.status_code, 403)
        self.assertFalse(Membership.objects.filter(user=self.other).exists())
        self.assertFalse(OrganizerInvitation.objects.exists())
        self.assertEqual(
            Membership.objects.get(organizer=self.hoi, user=self.member).role, "member"
        )
        self.assertEqual(
            Membership.objects.get(organizer=self.hoi, user=self.editor).role, "editor"
        )
        # Someone else's invitation: neither resent nor withdrawn nor taken over.
        foreign = self.make_invitation(email="fremd@example.org", by=self.editor)
        resp = self.as_user(self.member).post(self.inv_url(foreign, "resend/"))
        self.assertEqual(resp.status_code, 403)
        resp = self.as_user(self.member).delete(self.inv_url(foreign))
        self.assertEqual(resp.status_code, 403)
        resp = self.post({"email": "Fremd@example.org"}, by=self.member)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "already_invited"})
        foreign.refresh_from_db()
        self.assertEqual(foreign.invited_by, self.editor)
        self.assertEqual(foreign.resent_count, 0)
        self.assertFalse(SentMail.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_add_duplicate(self):
        resp = self.post({"user_id": self.member.pk}, by=self.admin)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"user_id": ["duplicate"]}})

    def test_add_local_account_rejected(self):
        local = get_user_model().objects.create(username="lokal")  # no subject
        for user_id in (local.pk, 999999, "1", True):
            with self.subTest(user_id=user_id):
                resp = self.post({"user_id": user_id}, by=self.admin)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid", "fields": {"user_id": ["invalid"]}})
        self.assertFalse(Membership.objects.filter(user=local).exists())

    def test_body_needs_exactly_one_of_user_id_or_email(self):
        for data in ({}, {"user_id": self.other.pk, "email": "x@example.org"}):
            with self.subTest(data=data):
                resp = self.post(data, by=self.admin)
                self.assertEqual(resp.status_code, 400)
                # Same helper and shape as the event team.
                self.assertEqual(
                    resp.json(), {"code": "invalid", "fields": {"non_field_errors": ["invalid"]}}
                )

    def test_unknown_role_invalid(self):
        for role in ("owner", "", None, ["member"], {"x": 1}, 1):
            with self.subTest(role=role):
                resp = self.post({"user_id": self.other.pk, "role": role}, by=self.admin)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid", "fields": {"role": ["invalid"]}})
                resp = self.post({"email": "x@example.org", "role": role}, by=self.admin)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid", "fields": {"role": ["invalid"]}})

    def test_add_rights(self):
        data = {"user_id": self.other.pk}
        self.assertEqual(self.post(data, by=self.creator).status_code, 404)
        self.assertEqual(self.post(data, by=self.km_admin).status_code, 404)
        self.assertEqual(self.post(data, by=None).status_code, 403)


class InviteTests(MembersSetup):
    def test_invite_sends_mail_with_key(self):
        resp = self.post({"email": " Neu@Example.org ", "role": "member"}, by=self.admin)
        self.assertEqual(resp.status_code, 201)
        invitation = OrganizerInvitation.objects.get()
        self.assertEqual(
            (invitation.email, invitation.role, invitation.invited_by, invitation.organizer),
            ("neu@example.org", "member", self.admin, self.hoi),
        )
        self.assertEqual(
            invitation.expires_at - invitation.created_at, timedelta(days=14)
        )
        body = resp.json()
        self.assertEqual(body["id"], invitation.pk)
        self.assertEqual(body["email"], "neu@example.org")
        self.assertEqual(body["role"], "member")
        self.assertEqual(body["invited_by"], "Hanna Admin")
        self.assertTrue(body["can_manage"])
        self.assertNotIn(invitation.token, resp.content.decode())
        sent = SentMail.objects.get()
        self.assertEqual(sent.key, f"org-invite:{invitation.pk}")
        self.assertEqual(sent.recipient, "neu@example.org")
        self.assertEqual(sent.reply_to, "chef@example.org")
        self.assertIsNotNone(sent.sent_at)
        # In the inviter's language (de).
        self.assertEqual(sent.subject, "Einladung: HOI in ticketBAR")
        self.assertIn(f"https://tickets.example.org/einladung/{invitation.token}", sent.body_text)
        self.assertIn("Hanna Admin", sent.body_text)
        self.assertIn("HOI", sent.body_text)
        self.assertIn("Mitglied", sent.body_text)
        self.assertEqual(len(mail.outbox), 1)

    def test_invite_mail_in_english_and_default_reply_to(self):
        inviter = self.make_user(username="lea", email="", language="en")
        Membership.objects.create(organizer=self.hoi, user=inviter, role="member")
        resp = self.post({"email": "neu@example.org"}, by=inviter)
        self.assertEqual(resp.status_code, 201)
        sent = SentMail.objects.get()
        self.assertEqual(sent.subject, "Invitation: HOI in ticketBAR")
        self.assertEqual(sent.reply_to, "hoi@example.org")
        self.assertIn("member", sent.body_text.lower())

    def test_member_invites_member(self):
        resp = self.post({"email": "neu@example.org"}, by=self.member)
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.json()["email"], "neu@example.org")  # own invitation
        self.assertEqual(OrganizerInvitation.objects.get().role, "member")

    def test_reinvite_renews_and_resends(self):
        invitation = self.make_invitation(
            role="editor", by=self.editor, created_at=now() - timedelta(days=10)
        )
        old_expiry = invitation.expires_at
        resp = self.post({"email": "neu@example.org", "role": "member"}, by=self.admin)
        self.assertEqual(resp.status_code, 200)
        invitation.refresh_from_db()
        self.assertEqual(invitation.resent_count, 1)
        self.assertEqual(invitation.invited_by, self.admin)
        self.assertEqual(invitation.role, "editor")  # the level stays
        self.assertGreater(invitation.expires_at, old_expiry)
        self.assertAlmostEqual(
            invitation.expires_at, now() + timedelta(days=14), delta=timedelta(minutes=1)
        )
        self.assertEqual(OrganizerInvitation.objects.count(), 1)
        self.assertEqual(SentMail.objects.get().key, f"org-invite:{invitation.pk}:1")
        # The inviter may re-invite their own invitation too.
        resp = self.post({"email": "neu@example.org"}, by=self.admin)
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{invitation.pk}:2").exists())

    def test_invite_admin_role_invalid(self):
        resp = self.post({"email": "neu@example.org", "role": "admin"}, by=self.admin)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"role": ["invalid"]}})
        self.assertFalse(OrganizerInvitation.objects.exists())

    def test_invite_invalid_email(self):
        for email in ("kein-mail", "", 5):
            with self.subTest(email=email):
                resp = self.post({"email": email}, by=self.admin)
                self.assertEqual(resp.status_code, 400)
                self.assertEqual(resp.json(), {"code": "invalid", "fields": {"email": ["invalid"]}})

    def test_invite_existing_member_case_insensitive(self):
        self.member.email = "Anna@Uni-Osnabrueck.de"
        self.member.save()
        resp = self.post({"email": "anna@uni-osnabrueck.DE"}, by=self.editor)
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "already_member"})
        self.assertFalse(OrganizerInvitation.objects.exists())
        self.assertFalse(SentMail.objects.exists())
        # An inactive account with that address is no member to speak of.
        self.member.is_active = False
        self.member.save()
        resp = self.post({"email": "anna@uni-osnabrueck.de"}, by=self.editor)
        self.assertEqual(resp.status_code, 201)

    def test_expired_invitation_not_reused(self):
        old = self.make_invitation(expires_at=now() - timedelta(minutes=1))
        resp = self.post({"email": "neu@example.org"}, by=self.member)
        self.assertEqual(resp.status_code, 201)
        new = OrganizerInvitation.objects.exclude(pk=old.pk).get()
        self.assertEqual(SentMail.objects.get().key, f"org-invite:{new.pk}")
        old.refresh_from_db()
        self.assertEqual(old.resent_count, 0)

    def test_invitation_of_other_organizer_is_independent(self):
        self.make_invitation(organizer=self.km, by=self.km_admin)
        resp = self.post({"email": "neu@example.org"}, by=self.member)
        self.assertEqual(resp.status_code, 201)


class RoleAndRemoveTests(MembersSetup):
    def test_editor_role_rejected(self):
        invalid = {"code": "invalid", "fields": {"role": ["invalid"]}}
        resp = self.post({"user_id": self.other.pk, "role": "editor"}, by=self.admin)
        self.assertEqual((resp.status_code, resp.json()), (400, invalid))
        resp = self.post({"email": "x@example.org", "role": "editor"}, by=self.admin)
        self.assertEqual((resp.status_code, resp.json()), (400, invalid))
        resp = self.as_user(self.admin).patch(
            self.member_url(self.member), {"role": "editor"}, format="json"
        )
        self.assertEqual((resp.status_code, resp.json()), (400, invalid))
        self.assertEqual(Membership.objects.get(user=self.member).role, "member")
        self.assertFalse(Membership.objects.filter(user=self.other).exists())
        self.assertFalse(OrganizerInvitation.objects.exists())

    def test_admin_invite_rejected(self):
        resp = self.post({"email": "x@example.org", "role": "admin"}, by=self.admin)
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"role": ["invalid"]})
        self.assertFalse(OrganizerInvitation.objects.exists())

    def test_admin_changes_role(self):
        resp = self.as_user(self.admin).patch(
            self.member_url(self.member), {"role": "admin"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual((body["user_id"], body["role"]), (self.member.pk, "admin"))
        self.assertEqual(body["email"], "mia@example.org")
        self.assertEqual(Membership.objects.get(user=self.member).role, "admin")
        resp = self.client.patch(self.member_url(self.member), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Membership.objects.get(user=self.member).role, "member")
        resp = self.client.patch(self.member_url(self.member), {"role": "chef"}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "invalid", "fields": {"role": ["invalid"]}})
        resp = self.client.patch(self.member_url(self.member), {}, format="json")
        self.assertEqual(resp.status_code, 400)
        resp = self.client.patch(self.member_url(self.other), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 404)

    def test_inactive_admin_does_not_count_for_last_admin(self):
        other_admin = self.make_user(username="zweit")
        Membership.objects.create(organizer=self.hoi, user=other_admin, role="admin")
        client = self.as_user(self.admin)
        resp = client.patch(self.member_url(self.admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 200)
        Membership.objects.filter(user=self.admin).update(role="admin")
        other_admin.is_active = False
        other_admin.save()
        resp = client.delete(self.member_url(self.admin))
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "last_admin"})
        resp = client.patch(self.member_url(self.admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(Membership.objects.get(user=self.admin).role, "admin")

    def test_deactivated_admin_can_be_demoted_and_removed(self):
        """The last *active* admin may still clean up a deactivated co-admin."""
        other_admin = self.make_user(username="zweit")
        Membership.objects.create(organizer=self.hoi, user=other_admin, role="admin")
        other_admin.is_active = False
        other_admin.save()
        client = self.as_user(self.admin)
        resp = client.patch(self.member_url(other_admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 200)
        Membership.objects.filter(user=other_admin).update(role="admin")
        resp = client.delete(self.member_url(other_admin))
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(Membership.objects.get(user=self.admin).role, "admin")

    def test_last_admin_guard_covers_demote_and_leave(self):
        client = self.as_user(self.admin)
        # Leaving (removing oneself) and demoting oneself.
        resp = client.delete(self.member_url(self.admin))
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "last_admin"})
        resp = client.patch(self.member_url(self.admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(resp.json(), {"code": "last_admin"})
        # Keeping the admin level is fine.
        resp = client.patch(self.member_url(self.admin), {"role": "admin"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Membership.objects.get(user=self.admin).role, "admin")
        # With a second admin, one may go; then the other is the last again.
        Membership.objects.filter(user=self.editor).update(role="admin")
        resp = client.delete(self.member_url(self.editor))
        self.assertEqual(resp.status_code, 204)
        Membership.objects.create(organizer=self.hoi, user=self.other, role="admin")
        resp = client.patch(self.member_url(self.other), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 200)
        resp = client.patch(self.member_url(self.admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 409)
        # The system admin may remove or demote the last admin.
        sys_client = self.as_user(self.sysadmin)
        resp = sys_client.patch(self.member_url(self.admin), {"role": "member"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(Membership.objects.filter(organizer=self.hoi, role="admin").exists())
        Membership.objects.filter(user=self.admin).update(role="admin")
        resp = sys_client.delete(self.member_url(self.admin))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Membership.objects.filter(organizer=self.hoi, role="admin").exists())

    def test_member_leaves_self(self):
        resp = self.as_user(self.member).delete(self.member_url(self.member))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(Membership.objects.filter(user=self.member).exists())
        # No membership and no login rule left: the organizer is invisible.
        resp = self.as_user(self.member).get(self.url())
        self.assertEqual(resp.status_code, 404)

    def test_member_cannot_remove_other(self):
        for target in (self.admin, self.editor):
            resp = self.as_user(self.member).delete(self.member_url(target))
            self.assertEqual(resp.status_code, 403)
        resp = self.as_user(self.editor).delete(self.member_url(self.member))
        self.assertEqual(resp.status_code, 403)
        # Login rule only or admin of another organizer: 404.
        for user, status in ((self.creator, 404), (self.km_admin, 404)):
            client = self.as_user(user)
            resp = client.delete(self.member_url(self.member))
            self.assertEqual(resp.status_code, status)
            resp = client.patch(self.member_url(self.member), {"role": "admin"}, format="json")
            self.assertEqual(resp.status_code, status)
        self.assertEqual(Membership.objects.filter(organizer=self.hoi).count(), 3)
        self.assertEqual(Membership.objects.get(user=self.member).role, "member")
        # Admins remove anyone; unknown members are 404.
        resp = self.as_user(self.admin).delete(self.member_url(self.member))
        self.assertEqual(resp.status_code, 204)
        self.assertEqual(self.client.delete(self.member_url(self.member)).status_code, 404)

    def test_remove_withdraws_open_invitations_of_removed(self):
        own = self.make_invitation(email="a@example.org", by=self.member)
        accepted = self.make_invitation(
            email="b@example.org", by=self.member, accepted_at=now(), accepted_by=self.other
        )
        others = self.make_invitation(email="c@example.org", by=self.editor)
        elsewhere = self.make_invitation(
            email="d@example.org", by=self.member, organizer=self.km
        )
        resp = self.as_user(self.admin).delete(self.member_url(self.member))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(OrganizerInvitation.objects.filter(pk=own.pk).exists())
        self.assertEqual(
            set(OrganizerInvitation.objects.values_list("pk", flat=True)),
            {accepted.pk, others.pk, elsewhere.pk},
        )

    def test_removed_member_keeps_team(self):
        event = make_event(self.hoi)
        TeamMember.objects.create(event=event, user=self.member)
        resp = self.as_user(self.admin).delete(self.member_url(self.member))
        self.assertEqual(resp.status_code, 204)
        self.assertTrue(TeamMember.objects.filter(event=event, user=self.member).exists())

    def test_member_changes_lock_organizer(self):
        Membership.objects.filter(user=self.editor).update(role="admin")
        client = self.as_user(self.admin)
        cases = [
            lambda: client.patch(self.member_url(self.member), {"role": "admin"}, format="json"),
            lambda: client.delete(self.member_url(self.member)),
            lambda: client.delete(self.member_url(self.editor)),
        ]
        for request in cases:
            with CaptureQueriesContext(connection) as ctx:
                resp = request()
            self.assertLess(resp.status_code, 300)
            locks = [
                q["sql"] for q in ctx.captured_queries
                if "FOR UPDATE" in q["sql"] and Organizer._meta.db_table in q["sql"]
            ]
            self.assertTrue(locks, "no SELECT ... FOR UPDATE on the organizer")


class InvitationManageTests(MembersSetup):
    def test_withdraw_own_and_admin_any(self):
        own = self.make_invitation(email="a@example.org", by=self.member)
        foreign = self.make_invitation(email="b@example.org", by=self.editor)
        resp = self.as_user(self.member).delete(self.inv_url(own))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(OrganizerInvitation.objects.filter(pk=own.pk).exists())
        self.assertEqual(self.client.delete(self.inv_url(own)).status_code, 404)
        resp = self.as_user(self.admin).delete(self.inv_url(foreign))
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(OrganizerInvitation.objects.exists())
        # Not reachable through another organizer.
        km_inv = self.make_invitation(organizer=self.km, by=self.km_admin)
        resp = self.as_user(self.admin).delete(f"{ORG}hoi/invitations/{km_inv.pk}/")
        self.assertEqual(resp.status_code, 404)
        resp = self.as_user(self.creator).delete(f"{ORG}hoi/invitations/{km_inv.pk}/")
        self.assertEqual(resp.status_code, 404)

    def test_resend_own_and_admin_any(self):
        own = self.make_invitation(email="a@example.org", by=self.member)
        resp = self.as_user(self.member).post(self.inv_url(own, "resend/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], own.pk)
        self.assertEqual(resp.json()["email"], "a@example.org")
        own.refresh_from_db()
        self.assertEqual(own.resent_count, 1)
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{own.pk}:1").exists())
        resp = self.as_user(self.admin).post(self.inv_url(own, "resend/"))
        self.assertEqual(resp.status_code, 200)
        own.refresh_from_db()
        self.assertEqual((own.resent_count, own.invited_by), (2, self.admin))
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{own.pk}:2").exists())

    def test_demoted_admin_cannot_renew_editor_invitation(self):
        # A legacy invitation: the level is no longer offered, the row may remain.
        invitation = self.make_invitation(email="x@example.org", role="editor", by=self.admin)
        Membership.objects.filter(user=self.editor).update(role="admin")
        resp = self.as_user(self.editor).patch(
            self.member_url(self.admin), {"role": "member"}, format="json"
        )
        self.assertEqual(resp.status_code, 200)
        client = self.as_user(self.admin)
        resp = client.post(self.inv_url(invitation, "resend/"))
        self.assertEqual(resp.status_code, 403)
        resp = client.post(self.url(), {"email": "x@example.org"}, format="json")
        self.assertEqual(resp.status_code, 403)
        invitation.refresh_from_db()
        self.assertEqual(
            (invitation.resent_count, invitation.role, invitation.invited_by),
            (0, "editor", self.admin),
        )
        self.assertEqual(SentMail.objects.count(), 0)
        # A member-level invitation of their own may still be renewed, and
        # withdrawing the editor invitation (removing access) is fine.
        own = self.make_invitation(email="y@example.org", by=self.admin)
        self.assertEqual(client.post(self.inv_url(own, "resend/")).status_code, 200)
        self.assertEqual(client.delete(self.inv_url(invitation)).status_code, 204)

    def test_resend_accepted_is_404(self):
        accepted = self.make_invitation(by=self.admin, accepted_at=now(), accepted_by=self.other)
        expired = self.make_invitation(
            email="x@example.org", by=self.admin, expires_at=now() - timedelta(days=1)
        )
        client = self.as_user(self.admin)
        for invitation in (accepted, expired):
            self.assertEqual(client.post(self.inv_url(invitation, "resend/")).status_code, 404)
            self.assertEqual(client.delete(self.inv_url(invitation)).status_code, 404)
        self.assertEqual(
            client.post(f"{ORG}hoi/invitations/999999/resend/").status_code, 404
        )
        self.assertFalse(SentMail.objects.exists())

    def test_withdraw_deletes_mails(self):
        def invite(email, by):
            resp = self.post({"email": email}, by=by)
            self.assertEqual(resp.status_code, 201)
            invitation = OrganizerInvitation.objects.get(email=email)
            self.as_user(by).post(self.inv_url(invitation, "resend/"))
            return invitation

        # Withdrawing.
        a = invite("a@example.org", self.member)
        # Another invitation's mail whose pk starts with the same digits stays.
        SentMail.objects.create(key=f"org-invite:{a.pk}0", recipient="x@example.org")
        self.assertEqual(SentMail.objects.filter(key__startswith=f"org-invite:{a.pk}:").count(), 1)
        self.as_user(self.member).delete(self.inv_url(a))
        self.assertEqual(
            list(SentMail.objects.values_list("key", flat=True)), [f"org-invite:{a.pk}0"]
        )
        # Removing the inviting person.
        b = invite("b@example.org", self.member)
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{b.pk}").exists())
        self.as_user(self.admin).delete(self.member_url(self.member))
        self.assertFalse(SentMail.objects.filter(key__startswith=f"org-invite:{b.pk}").exists())
        # Deleting the organizer.
        c = invite("c@example.org", self.admin)
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{c.pk}").exists())
        resp = self.as_user(self.sysadmin).delete(f"{ORG}hoi/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(SentMail.objects.filter(key__startswith=f"org-invite:{c.pk}").exists())
        self.assertTrue(SentMail.objects.filter(key=f"org-invite:{a.pk}0").exists())

    def test_organizer_delete_refused_keeps_mails(self):
        self.post({"email": "a@example.org"}, by=self.admin)
        make_event(self.hoi)
        resp = self.as_user(self.sysadmin).delete(f"{ORG}hoi/")
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(SentMail.objects.count(), 1)


class OrganizerRoleTests(MembersSetup):
    def test_organizer_list_has_role(self):
        cases = [
            (self.admin, {"hoi": "admin"}),
            (self.editor, {"hoi": "editor"}),
            (self.member, {"hoi": "member"}),
            (self.creator, {"hoi": None}),
            (self.sysadmin, {"hoi": "admin", "km": "admin"}),
        ]
        for user, expected in cases:
            with self.subTest(user=user.username):
                resp = self.as_user(user).get(ORG)
                self.assertEqual({o["slug"]: o["role"] for o in resp.json()}, expected)
        # Detail and update carry it too.
        resp = self.as_user(self.member).get(f"{ORG}hoi/")
        self.assertEqual(resp.json()["role"], "member")
        self.assertFalse(resp.json()["is_admin"])
        resp = self.as_user(self.admin).patch(f"{ORG}hoi/", {"name": "HOI"}, format="json")
        self.assertEqual(resp.json()["role"], "admin")
        resp = self.as_user(self.sysadmin).post(
            ORG,
            {"name": "Neu", "slug": "neu", "contact_email": "n@x.de", "consent_label": "N"},
            format="json",
        )
        self.assertEqual(resp.json()["role"], "admin")

    def test_old_admin_routes_are_gone(self):
        resp = self.as_user(self.admin).get(f"{ORG}hoi/admins/")
        self.assertEqual(resp.status_code, 404)
