# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Shared test setup for the management API (real session + CSRF)."""
from django.conf import settings
from django.middleware.csrf import _get_new_csrf_string
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.testing import make_user


class ManageTestCase(TestCase):
    """Clients log in through the session and send a CSRF token like the SPA."""

    def client_for(self, user=None, *, csrf=True):
        client = APIClient(enforce_csrf_checks=True)
        if user is not None:
            client.force_login(user)
        if csrf:
            token = _get_new_csrf_string()
            client.cookies[settings.CSRF_COOKIE_NAME] = token
            client.credentials(HTTP_X_CSRFTOKEN=token)
        return client

    def as_user(self, user=None, **kw):
        self.client = self.client_for(user, **kw)
        return self.client

    @staticmethod
    def make_user(**kw):
        return make_user(**kw)
