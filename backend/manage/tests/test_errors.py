# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.test import SimpleTestCase
from rest_framework import exceptions

from events.codes import CodeError
from manage.errors import ApiError, handle
from registrations.services import RegistrationError


class HandleTests(SimpleTestCase):
    def check(self, exc, status, body):
        resp = handle(exc)
        self.assertIsNotNone(resp)
        self.assertEqual((resp.status_code, resp.data), (status, body))

    def test_registration_error(self):
        self.check(RegistrationError("already_registered"), 409, {"code": "already_registered"})
        self.check(RegistrationError("not_pending"), 409, {"code": "not_pending"})
        self.check(RegistrationError("invalid_answers"), 400, {"code": "invalid_answers"})

    def test_code_error(self):
        self.check(CodeError("expired"), 400, {"code": "code_expired"})

    def test_django_validation_error(self):
        exc = DjangoValidationError(
            {
                "auto_limit": DjangoValidationError("x", code="auto_limit_range"),
                "release_at": DjangoValidationError("y"),
            }
        )
        self.check(
            exc,
            400,
            {
                "code": "invalid",
                "fields": {"auto_limit": ["auto_limit_range"], "release_at": ["invalid"]},
            },
        )
        self.check(
            DjangoValidationError("z", code="bad"),
            400,
            {"code": "invalid", "fields": {"non_field_errors": ["bad"]}},
        )
        self.check(
            DjangoValidationError({"__all__": [DjangoValidationError("z", code="bad")]}),
            400,
            {"code": "invalid", "fields": {"non_field_errors": ["bad"]}},
        )

    def test_drf_errors(self):
        self.check(exceptions.ParseError(), 400, {"code": "invalid_json"})
        self.check(exceptions.NotAuthenticated(), 403, {"code": "forbidden"})
        self.check(exceptions.PermissionDenied(), 403, {"code": "forbidden"})
        self.check(DjangoPermissionDenied(), 403, {"code": "forbidden"})
        self.check(exceptions.NotFound(), 404, {"code": "not_found"})
        self.check(Http404(), 404, {"code": "not_found"})
        self.check(exceptions.MethodNotAllowed("PUT"), 405, {"code": "method_not_allowed"})
        self.check(
            exceptions.ValidationError({"a": ["x"]}, code="duplicate"),
            400,
            {"code": "invalid", "fields": {"a": ["duplicate"]}},
        )
        self.check(
            exceptions.ValidationError("x", code="bad"),
            400,
            {"code": "invalid", "fields": {"non_field_errors": ["bad"]}},
        )

    def test_api_error(self):
        self.check(ApiError("venue_in_use", status=409), 409, {"code": "venue_in_use"})

    def test_unknown_exception_is_not_handled(self):
        self.assertIsNone(handle(ValueError("boom")))
