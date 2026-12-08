# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Error responses of the management API: always ``{"code": ..., "fields"?: ...}``.

``handle`` is used by ``ManageAPIView.handle_exception`` only, so the rest of
the project keeps DRF's default error format.
"""
from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions
from rest_framework import status as http
from rest_framework.response import Response
from rest_framework.settings import api_settings

from events.codes import CodeError
from registrations.api import CONFLICT_CODES as _PUBLIC_CONFLICT_CODES
from registrations.services import RegistrationError

# RegistrationError codes that mean "the current state forbids this" (409);
# every other code is a bad request (400).
CONFLICT_CODES = frozenset(
    _PUBLIC_CONFLICT_CODES
    | {"expired", "not_verifiable", "not_cancellable", "not_pending", "unverified"}
    | {"invalid_transition", "not_publishable", "seats_below_held", "quota_in_use"}
    | {"quota_has_waitlist"}
    | {"confirmation_required", "not_waitlisted", "event_started", "no_seat"}
    | {"not_confirmable", "decision_notified"}
    | {"stale", "not_accepted"}
)
NON_FIELD_KEY = api_settings.NON_FIELD_ERRORS_KEY


class ApiError(Exception):
    """A domain error with a stable code, e.g. ``ApiError("venue_in_use", status=409)``."""

    def __init__(self, code, *, status=http.HTTP_400_BAD_REQUEST, fields=None):
        super().__init__(code)
        self.code = code
        self.status = status
        self.fields = fields


def error(code, status, fields=None):
    body = {"code": code}
    if fields is not None:
        body["fields"] = fields
    return Response(body, status=status)


def invalid(fields):
    """400 ``{"code": "invalid", "fields": {field: [code, ...]}}``."""
    return error("invalid", http.HTTP_400_BAD_REQUEST, fields)


def _django_validation_codes(exc):
    if hasattr(exc, "error_dict"):
        fields = {}
        for field, errors in exc.error_dict.items():
            key = NON_FIELD_KEY if field == NON_FIELD_ERRORS else field
            fields.setdefault(key, []).extend(e.code or "invalid" for e in errors)
        return fields
    return {NON_FIELD_KEY: [e.code or "invalid" for e in exc.error_list]}


def _flatten_codes(codes):
    """DRF ``get_codes()`` of a list/nested error -> flat list of strings."""
    if isinstance(codes, str):
        return [codes]
    if isinstance(codes, dict):
        return [c for value in codes.values() for c in _flatten_codes(value)]
    return [c for value in codes for c in _flatten_codes(value)]


def _drf_validation_codes(exc):
    codes = exc.get_codes()
    if isinstance(codes, dict):
        return {field: _flatten_codes(value) for field, value in codes.items()}
    return {NON_FIELD_KEY: _flatten_codes(codes)}


def handle(exc):
    """Map ``exc`` to an error Response, or return None for unexpected errors."""
    if isinstance(exc, ApiError):
        return error(exc.code, exc.status, exc.fields)
    if isinstance(exc, RegistrationError):
        status = http.HTTP_409_CONFLICT if exc.code in CONFLICT_CODES else http.HTTP_400_BAD_REQUEST
        return error(exc.code, status, getattr(exc, "fields", None))
    if isinstance(exc, CodeError):
        return error(f"code_{exc.reason}", http.HTTP_400_BAD_REQUEST)
    if isinstance(exc, DjangoValidationError):
        return invalid(_django_validation_codes(exc))
    if isinstance(exc, exceptions.ValidationError):
        return invalid(_drf_validation_codes(exc))
    if isinstance(exc, exceptions.ParseError):
        return error("invalid_json", http.HTTP_400_BAD_REQUEST)
    if isinstance(
        exc,
        exceptions.NotAuthenticated
        | exceptions.AuthenticationFailed
        | exceptions.PermissionDenied
        | DjangoPermissionDenied,
    ):
        return error("forbidden", http.HTTP_403_FORBIDDEN)
    if isinstance(exc, exceptions.NotFound | Http404):
        return error("not_found", http.HTTP_404_NOT_FOUND)
    if isinstance(exc, exceptions.APIException):
        # MethodNotAllowed, UnsupportedMediaType, Throttled, ...
        response = error(exc.default_code, exc.status_code)
        if isinstance(exc, exceptions.Throttled) and exc.wait is not None:
            response["Retry-After"] = str(int(exc.wait))
        return response
    return None
