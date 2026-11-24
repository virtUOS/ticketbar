# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from datetime import timedelta

from django.core import mail
from django.test import override_settings
from django.utils.timezone import now

from events.models import InviteCode, Quota, TeamMember
from events.testing import make_event, make_organizer, make_quota
from mailing.models import SentMail
from manage.tests.base import ManageTestCase

BASE = "/api/manage/events/"


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    TICKETBAR_PUBLIC_BASE_URL="https://tickets.example.org",
)
class CodeTests(ManageTestCase):
    def setUp(self):
        self.org = make_organizer(contact_email="hoi@example.org")
        self.event = make_event(self.org, title="Sommerfest", slug="sommerfest")
        self.public = self.event.quotas.get()
        self.quota = make_quota(self.event, name="Gäste", access=Quota.Access.CODE)
        self.user = self.make_user(username="mia", email="mia@example.org", language="de")
        TeamMember.objects.create(event=self.event, user=self.user)
        self.url = f"{BASE}{self.event.pk}/codes/"

    def post(self, body, url=None, user=None):
        return self.as_user(user or self.user).post(url or self.url, body, format="json")

    def create_personal(self, *emails):
        res = self.post({"quota_id": self.quota.pk, "kind": "personal", "emails": list(emails)})
        self.assertEqual(res.status_code, 201, res.content)
        return res.json()

    def test_generate_personal_for_emails(self):
        data = self.create_personal(" Anna@Example.org ", "ben@example.org", "anna@example.org")
        self.assertEqual([c["email"] for c in data], ["anna@example.org", "ben@example.org"])
        self.assertTrue(all(c["kind"] == "personal" and c["max_uses"] == 1 for c in data))
        self.assertEqual(
            data[0]["link"], f"https://tickets.example.org/e/sommerfest?code={data[0]['code']}"
        )
        self.assertIsNone(data[0]["sent_at"])

    def test_generate_shared_and_list_filter(self):
        res = self.post({"quota_id": self.quota.pk, "kind": "shared", "count": 3, "max_uses": 5})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(len(res.json()), 3)
        self.assertEqual(res.json()[0]["max_uses"], 5)
        other = make_quota(self.event, name="Mehr", access=Quota.Access.CODE)
        self.post({"quota_id": other.pk, "kind": "shared"})
        self.as_user(self.user)
        self.assertEqual(len(self.client.get(self.url).json()), 4)
        listed = self.client.get(f"{self.url}?quota={other.pk}").json()
        self.assertEqual([c["quota_id"] for c in listed], [other.pk])

    def test_validation(self):
        past = (now() - timedelta(days=1)).isoformat()
        for body in (
            {"quota_id": self.quota.pk, "kind": "shared", "count": 501},
            {"quota_id": self.quota.pk, "kind": "shared", "max_uses": 0},
            {"quota_id": self.quota.pk, "kind": "nope"},
            {"quota_id": self.quota.pk, "kind": "personal", "emails": ["kaputt"]},
            {"quota_id": self.quota.pk, "kind": "shared", "expires_at": past},
        ):
            res = self.post(body)
            self.assertEqual(res.status_code, 400, body)
            self.assertEqual(res.json()["code"], "invalid")
        self.assertEqual(InviteCode.objects.count(), 0)

    def test_only_code_quotas(self):
        res = self.post({"quota_id": self.public.pk, "kind": "shared"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json(), {"code": "quota_not_code"})
        foreign = make_quota(make_event(self.org), access=Quota.Access.CODE)
        self.assertEqual(self.post({"quota_id": foreign.pk, "kind": "shared"}).status_code, 404)

    def test_send_mails_once_and_resend(self):
        a, b = self.create_personal("anna@example.org", "ben@example.org")
        shared = self.post({"quota_id": self.quota.pk, "kind": "shared"}).json()[0]
        url = f"{self.url}send/"
        res = self.post({"ids": [a["id"], shared["id"], 999999]}, url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.json()["results"],
            {str(a["id"]): "sent", str(shared["id"]): "no_email", "999999": "not_found"},
        )
        self.assertEqual(len(mail.outbox), 1)
        msg = mail.outbox[0]
        self.assertEqual(msg.to, ["anna@example.org"])
        self.assertEqual(msg.subject, "Ihre Einladung: Sommerfest")
        self.assertEqual(msg.reply_to, ["hoi@example.org"])
        self.assertIn(a["code"], msg.body)
        self.assertIn(a["link"], msg.body)
        self.assertIn("Sommerfest", msg.body)
        # Not resent without resend; others still go out.
        res = self.post({"ids": [a["id"], b["id"]]}, url)
        self.assertEqual(
            res.json()["results"], {str(a["id"]): "already_sent", str(b["id"]): "sent"}
        )
        self.assertEqual(len(mail.outbox), 2)
        res = self.post({"ids": [a["id"]], "resend": True}, url)
        self.assertEqual(res.json()["results"], {str(a["id"]): "sent"})
        self.assertEqual(len(mail.outbox), 3)
        self.post({"ids": [a["id"]], "resend": True}, url)
        self.assertEqual(len(mail.outbox), 4)
        keys = set(SentMail.objects.values_list("key", flat=True))
        self.assertEqual(
            keys,
            {f"invite-code:{a['id']}", f"invite-code:{a['id']}:1", f"invite-code:{a['id']}:2",
             f"invite-code:{b['id']}"},
        )
        invite = InviteCode.objects.get(pk=a["id"])
        self.assertEqual(invite.sent_count, 3)
        self.assertIsNotNone(invite.sent_at)

    def test_send_skips_expired_code(self):
        a = self.create_personal("anna@example.org")[0]
        InviteCode.objects.filter(pk=a["id"]).update(expires_at=now())
        res = self.post({"ids": [a["id"]], "resend": True}, f"{self.url}send/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["results"], {str(a["id"]): "expired"})
        self.assertEqual(mail.outbox, [])
        invite = InviteCode.objects.get(pk=a["id"])
        self.assertIsNone(invite.sent_at)
        self.assertEqual(invite.sent_count, 0)

    def test_send_english_for_english_sender(self):
        self.user.language = "en"
        self.user.save()
        a = self.create_personal("anna@example.org")[0]
        self.post({"ids": [a["id"]]}, f"{self.url}send/")
        self.assertEqual(mail.outbox[0].subject, "Your invitation: Sommerfest")

    def test_delete_unused_code(self):
        a = self.create_personal("anna@example.org")[0]
        res = self.as_user(self.user).delete(f"{self.url}{a['id']}/")
        self.assertEqual(res.status_code, 204)
        self.assertFalse(InviteCode.objects.filter(pk=a["id"]).exists())

    def test_delete_used_code_expires_instead(self):
        a = self.create_personal("anna@example.org")[0]
        InviteCode.objects.filter(pk=a["id"]).update(uses=1)
        res = self.as_user(self.user).delete(f"{self.url}{a['id']}/")
        self.assertEqual(res.status_code, 200)
        self.assertLessEqual(InviteCode.objects.get(pk=a["id"]).expires_at, now())
        self.assertIsNotNone(res.json()["expires_at"])

    def test_writes_blocked_on_locked_and_cancelled_events(self):
        self.event.locked_by_admin = True
        self.event.save()
        res = self.post({"quota_id": self.quota.pk, "kind": "shared"})
        self.assertEqual((res.status_code, res.json()["code"]), (403, "event_locked"))
        self.event.locked_by_admin = False
        self.event.status = "cancelled"
        self.event.save()
        res = self.post({"quota_id": self.quota.pk, "kind": "shared"})
        self.assertEqual((res.status_code, res.json()["code"]), (409, "event_cancelled"))

    def test_codes_404_for_foreign_event(self):
        other = make_event(make_organizer())
        quota = make_quota(other, access=Quota.Access.CODE)
        code = InviteCode.objects.create(quota=quota, code="ABC", kind="shared")
        url = f"{BASE}{other.pk}/codes/"
        client = self.as_user(self.user)
        self.assertEqual(client.get(url).status_code, 404)
        self.assertEqual(self.post({"quota_id": quota.pk, "kind": "shared"}, url).status_code, 404)
        self.assertEqual(self.post({"ids": [code.pk]}, f"{url}send/").status_code, 404)
        self.assertEqual(client.delete(f"{url}{code.pk}/").status_code, 404)
        # A code of another event is invisible through one's own event.
        res = client.delete(f"{self.url}{code.pk}/")
        self.assertEqual(res.status_code, 404)
        res = self.post({"ids": [code.pk]}, f"{self.url}send/")
        self.assertEqual(res.json()["results"], {str(code.pk): "not_found"})
