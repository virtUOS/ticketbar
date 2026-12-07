# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.contrib.auth import get_user_model

from events.models import TeamMember
from events.testing import make_event, make_organizer
from manage.tests.base import ManageTestCase
from organizers.models import LoginRule, Membership

URL = "/api/manage/users/"


class UserSearchTests(ManageTestCase):
    def setUp(self):
        self.hoi = make_organizer(slug="hoi")
        self.admin = self.make_user(username="chef")
        Membership.objects.create(organizer=self.hoi, user=self.admin, role="admin")
        self.anna = self.make_user(
            username="anna.m", first_name="Anna", last_name="Müller", email="anna@uos.de"
        )
        self.bernd = self.make_user(username="bschmidt", email="bernd.mueller@uos.de")

    def test_user_search_requires_3_chars_and_only_oidc(self):
        get_user_model().objects.create(username="muelleradmin", email="m@x.de")  # no subject
        get_user_model().objects.create(username="muellerleer", subject="", email="l@x.de")
        self.make_user(username="muellerinaktiv", is_active=False)
        client = self.as_user(self.admin)

        resp = client.get(URL, {"q": "mu"})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json(), {"code": "query_too_short"})
        self.assertEqual(client.get(URL).status_code, 400)
        self.assertEqual(client.get(URL, {"q": "  mu  "}).status_code, 400)

        resp = client.get(URL, {"q": "MÜLLER"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.json(), [{"id": self.anna.pk, "name": "Anna Müller", "email": "a***@uos.de"}]
        )

    def test_email_matched_only_with_at_sign(self):
        client = self.as_user(self.admin)
        # Without "@" the e-mail address is not searched ...
        self.assertEqual(client.get(URL, {"q": "mueller"}).json(), [])
        self.assertEqual(client.get(URL, {"q": "uos.de"}).json(), [])
        # ... with "@" only as a case-insensitive prefix of the full address;
        # a prefix match stays masked ...
        resp = client.get(URL, {"q": "Bernd.Mueller@"})
        self.assertEqual(
            resp.json(), [{"id": self.bernd.pk, "name": "bschmidt", "email": "b***@uos.de"}]
        )
        # ... and only the complete address (any case) is shown unmasked.
        resp = client.get(URL, {"q": " Bernd.Mueller@UOS.de "})
        self.assertEqual(
            resp.json(), [{"id": self.bernd.pk, "name": "bschmidt", "email": "bernd.mueller@uos.de"}]
        )
        self.assertEqual(client.get(URL, {"q": "mueller@uos"}).json(), [])
        self.assertEqual(client.get(URL, {"q": "@uos.de"}).json(), [])

    def test_email_masked_for_name_matches(self):
        resp = self.as_user(self.admin).get(URL, {"q": "bschm"})
        self.assertEqual(
            resp.json(), [{"id": self.bernd.pk, "name": "bschmidt", "email": "b***@uos.de"}]
        )
        mailname = self.make_user(username="karl@uos.de", email="karl@uos.de")
        resp = self.as_user(self.admin).get(URL, {"q": "karl"})
        self.assertEqual(
            resp.json(), [{"id": mailname.pk, "name": "k***@uos.de", "email": "k***@uos.de"}]
        )
        nomail = self.make_user(username="ohnemail", email="")
        resp = self.as_user(self.admin).get(URL, {"q": "ohnemail"})
        self.assertEqual(resp.json(), [{"id": nomail.pk, "name": "ohnemail", "email": ""}])

    def test_system_admin_sees_and_searches_full_email(self):
        sysadmin = self.make_user(is_staff=True)
        client = self.as_user(sysadmin)
        resp = client.get(URL, {"q": "mueller"})
        self.assertEqual(
            resp.json(), [{"id": self.bernd.pk, "name": "bschmidt", "email": "bernd.mueller@uos.de"}]
        )
        resp = client.get(URL, {"q": "anna.m"})
        self.assertEqual(resp.json()[0]["email"], "anna@uos.de")

    def test_max_20_results(self):
        for i in range(25):
            self.make_user(username=f"treffer{i:02d}")
        resp = self.as_user(self.admin).get(URL, {"q": "treffer"})
        self.assertEqual(len(resp.json()), 20)

    def test_rights(self):
        self.assertEqual(self.as_user(None).get(URL, {"q": "anna"}).status_code, 403)
        nobody = self.make_user()
        resp = self.as_user(nobody).get(URL, {"q": "anna"})
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json(), {"code": "forbidden"})
        # Permission is checked before the query.
        self.assertEqual(self.as_user(nobody).get(URL, {"q": "a"}).status_code, 403)

        creator = self.make_user(claims={"groups": ["g"]})
        LoginRule.objects.create(organizer=self.hoi, claim_key="groups", claim_values=["g"])
        self.assertEqual(self.as_user(creator).get(URL, {"q": "anna"}).status_code, 200)

        team = self.make_user()
        TeamMember.objects.create(event=make_event(), user=team)
        self.assertEqual(self.as_user(team).get(URL, {"q": "anna"}).status_code, 200)

        sysadmin = self.make_user(is_staff=True)
        self.assertEqual(self.as_user(sysadmin).get(URL, {"q": "anna"}).status_code, 200)
