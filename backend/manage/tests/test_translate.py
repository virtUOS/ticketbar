# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from unittest import mock

from django.core.cache import cache
from django.test import override_settings

from manage.tests.test_events import EventSetup

URL = "/api/translate/"
BODY = {"text": "Bitte Laptop mitbringen", "source": "de", "target": "en"}
ENABLED = {"CONTENT_TRANSLATION_PROVIDER": "libretranslate", "LIBRETRANSLATE_URL": "http://lt"}


@override_settings(**ENABLED)
class TranslateTests(EventSetup):
    def setUp(self):
        super().setUp()
        cache.clear()

    def post(self, user, body=BODY):
        return self.as_user(user).post(URL, body, format="json")

    @mock.patch(
        "basicbar_integrations.translation_service.translate", return_value="Please bring a laptop"
    )
    def test_manager_gets_translation(self, translate):
        resp = self.post(self.hoi_admin)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json(), {"translated": "Please bring a laptop"})
        translate.assert_called_once_with("Bitte Laptop mitbringen", "de", "en", html=False)

    @mock.patch("basicbar_integrations.translation_service.translate")
    def test_user_without_management_role_forbidden(self, translate):
        self.assertEqual(self.post(self.nobody).status_code, 403)
        self.assertEqual(self.client_for(None).post(URL, BODY, format="json").status_code, 403)
        translate.assert_not_called()

    @mock.patch("basicbar_integrations.translation_service.translate")
    def test_text_too_long(self, translate):
        resp = self.post(self.hoi_admin, {**BODY, "text": "x" * 5001})
        self.assertEqual(resp.status_code, 400)
        translate.assert_not_called()
        with mock.patch(
            "basicbar_integrations.translation_service.translate", return_value="ok"
        ):
            self.assertEqual(self.post(self.hoi_admin, {**BODY, "text": "x" * 5000}).status_code, 200)

    def test_non_object_body(self):
        resp = self.as_user(self.hoi_admin).post(URL, ["text"], format="json")
        self.assertEqual(resp.status_code, 400)

    @override_settings(CONTENT_TRANSLATION_PROVIDER="none")
    def test_disabled_returns_503(self):
        self.assertEqual(self.post(self.hoi_admin).status_code, 503)

    @override_settings(TICKETBAR_THROTTLE_TRANSLATE="2/hour")
    @mock.patch("basicbar_integrations.translation_service.translate", return_value="ok")
    def test_throttled_per_user(self, translate):
        client = self.as_user(self.hoi_admin)
        for _ in range(2):
            self.assertEqual(client.post(URL, BODY, format="json").status_code, 200)
        self.assertEqual(client.post(URL, BODY, format="json").status_code, 429)
        # Another account has its own budget.
        self.assertEqual(self.post(self.sysadmin).status_code, 200)

    @mock.patch("basicbar_integrations.translation_service.translate", return_value="ok")
    def test_csrf_required(self, translate):
        client = self.client_for(self.hoi_admin, csrf=False)
        self.assertEqual(client.post(URL, BODY, format="json").status_code, 403)
        translate.assert_not_called()
