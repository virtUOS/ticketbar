# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from events.models import Question, QuestionTemplate
from manage.tests.test_events import EventSetup

URL = "/api/manage/question-templates/"

BODY = {
    "label_de": "Essen?",
    "label_en": "Food?",
    "hint_de": "Bitte wählen",
    "hint_en": "Please choose",
    "kind": "choice",
    "options": ["Vegan", "Alles"],
    "options_en": ["Vegan", "Anything"],
    "required": True,
}


def make_template(**kw):
    data = {**BODY, **kw}
    return QuestionTemplate.objects.create(**data)


class QuestionTemplateTests(EventSetup):
    def questions_url(self):
        return self.url(suffix="questions/")

    def test_sysadmin_crud_template(self):
        self.sysadmin.first_name = "Sys"
        self.sysadmin.last_name = "Admin"
        self.sysadmin.save()
        client = self.as_user(self.sysadmin)
        resp = client.post(URL, BODY, format="json")
        self.assertEqual(resp.status_code, 201, resp.content)
        body = resp.json()
        tid = body["id"]
        for key, value in BODY.items():
            self.assertEqual(body[key], value, key)
        self.assertEqual(body["updated_by_name"], "Sys Admin")
        self.assertTrue(body["is_active"])
        resp = client.post(URL, {**BODY, "label_de": "Zweite"}, format="json")
        self.assertEqual(resp.json()["position"], body["position"] + 1)

        resp = client.patch(f"{URL}{tid}/", {"label_de": "Verpflegung?", "hint_en": ""}, format="json")
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()["label_de"], "Verpflegung?")
        self.assertEqual(resp.json()["hint_en"], "")
        resp = client.patch(f"{URL}{tid}/", {"is_active": False}, format="json")
        self.assertFalse(resp.json()["is_active"])
        self.assertEqual(len(client.get(URL).json()), 2)  # sysadmin still sees it
        resp = client.delete(f"{URL}{tid}/")
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(QuestionTemplate.objects.filter(pk=tid).exists())
        self.assertEqual(client.patch(f"{URL}{tid}/", {}, format="json").status_code, 404)

    def test_non_sysadmin_cannot_write(self):
        template = make_template()
        for user in (self.member, self.hoi_admin):
            client = self.as_user(user)
            self.assertEqual(client.post(URL, BODY, format="json").status_code, 403)
            self.assertEqual(
                client.patch(f"{URL}{template.pk}/", {"label_de": "X"}, format="json").status_code,
                403,
            )
            self.assertEqual(client.delete(f"{URL}{template.pk}/").status_code, 403)
        self.assertEqual(QuestionTemplate.objects.get().label_de, "Essen?")

    def test_manager_sees_only_active(self):
        make_template(label_de="Aktiv")
        make_template(label_de="Aus", is_active=False)
        resp = self.as_user(self.member).get(URL)
        self.assertEqual([t["label_de"] for t in resp.json()], ["Aktiv"])
        self.assertEqual(self.as_user(self.nobody).get(URL).status_code, 403)

    def test_updated_by_name_only_for_sysadmin(self):
        self.sysadmin.first_name = "Sys"
        self.sysadmin.last_name = "Admin"
        self.sysadmin.save()
        template = make_template()
        template.updated_by = self.sysadmin
        template.save()
        self.assertEqual(self.as_user(self.sysadmin).get(URL).json()[0]["updated_by_name"], "Sys Admin")
        self.assertEqual(self.as_user(self.member).get(URL).json()[0]["updated_by_name"], "")

    def test_template_options_en_duplicate(self):
        resp = self.as_user(self.sysadmin).post(
            URL, {**BODY, "options_en": ["Same", "Same"]}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"options_en": ["options_en_duplicate"]})

    def test_template_options_en_mismatch(self):
        resp = self.as_user(self.sysadmin).post(
            URL, {**BODY, "options_en": ["Only one"]}, format="json"
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"options_en": ["options_en_mismatch"]})

    def test_hint_max_length(self):
        client = self.as_user(self.sysadmin)
        resp = client.post(URL, {**BODY, "hint_de": "x" * 501}, format="json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["fields"], {"hint_de": ["max_length"]})
        resp = client.post(URL, {**BODY, "hint_en": "x" * 501}, format="json")
        self.assertEqual(resp.json()["fields"], {"hint_en": ["max_length"]})
        resp = client.post(URL, {**BODY, "hint_de": "x" * 500}, format="json")
        self.assertEqual(resp.status_code, 201)
        # Event questions enforce it too.
        resp = self.as_user(self.member).post(
            self.questions_url(), {"label_de": "F", "kind": "bool", "hint_de": "x" * 501},
            format="json",
        )
        self.assertEqual(resp.json()["fields"], {"hint_de": ["max_length"]})

    def test_apply_template_copies_fields(self):
        Question.objects.create(event=self.event, label_de="Alt", kind="bool", position=4)
        template = make_template()
        resp = self.as_user(self.member).post(
            self.questions_url(), {"template": template.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        question = Question.objects.get(pk=resp.json()["id"])
        self.assertEqual(question.event, self.event)
        self.assertEqual(question.position, 5)
        for key, value in template.question_fields().items():
            self.assertEqual(getattr(question, key), value, key)
        self.assertEqual(resp.json()["hint_en"], "Please choose")

    def test_apply_template_carries_allow_other_and_in_form(self):
        template = make_template(allow_other=True, in_form=False)
        resp = self.as_user(self.member).post(
            self.questions_url(), {"template": template.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 201, resp.content)
        question = Question.objects.get(pk=resp.json()["id"])
        self.assertTrue(question.allow_other)
        self.assertFalse(question.in_form)

    def test_template_change_does_not_touch_question(self):
        template = make_template()
        resp = self.as_user(self.member).post(
            self.questions_url(), {"template": template.pk}, format="json"
        )
        qid = resp.json()["id"]
        before = self.client.get(self.questions_url()).json()
        admin = self.as_user(self.sysadmin)
        admin.patch(f"{URL}{template.pk}/", {"label_de": "Neu", "options": ["a", "b"],
                                             "options_en": ["a", "b"]}, format="json")
        admin.delete(f"{URL}{template.pk}/")
        after = self.as_user(self.member).get(self.questions_url()).json()
        self.assertEqual(before, after)
        self.assertEqual(Question.objects.get(pk=qid).label_de, "Essen?")

    def test_apply_inactive_or_missing_template(self):
        inactive = make_template(is_active=False)
        active = make_template()
        client = self.as_user(self.member)
        for payload in (
            {"template": inactive.pk},
            {"template": 999999},
            {"template": "abc"},
            {"template": None},
            {"template": active.pk, "label_de": "Anders"},
        ):
            resp = client.post(self.questions_url(), payload, format="json")
            self.assertEqual(resp.status_code, 400, payload)
            self.assertEqual(resp.json()["fields"], {"template": ["invalid"]}, payload)
        self.assertFalse(Question.objects.exists())

    def test_apply_requires_writable_event(self):
        template = make_template()
        resp = self.as_user(self.nobody).post(
            self.questions_url(), {"template": template.pk}, format="json"
        )
        self.assertEqual(resp.status_code, 404)
