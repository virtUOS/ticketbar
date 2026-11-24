# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public, unauthenticated registration API.

No session authentication (hence no CSRF), throttled per hashed client IP.
GET requests never change state: verifying and cancelling are POST-only, so
link scanners following mail links cannot trigger them.
"""
from django.http import HttpResponse
from django.utils import timezone, translation
from rest_framework import status as http
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.throttling import PublicReadThrottle, PublicWriteThrottle
from events import codes
from events.models import Event
from mailing.ics import ICS_FILENAME, build_ics
from registrations import services
from registrations.engine.status import CONFIRMED
from registrations.models import Registration
from registrations.serializers import (
    LANGUAGES,
    PUBLIC_EVENT_STATUSES,
    RegistrationInputSerializer,
    my_registration,
    public_event,
)

CONFLICT_CODES = {"already_registered", "closed", "no_open_quota", "full_closed"}
NOT_FOUND = {"code": "not_found"}


def error_response(exc):
    status = http.HTTP_409_CONFLICT if exc.code in CONFLICT_CODES else http.HTTP_400_BAD_REQUEST
    return Response({"code": exc.code}, status=status)


def _public_events():
    return Event.objects.select_related("venue", "organizer").filter(
        status__in=PUBLIC_EVENT_STATUSES, locked_by_admin=False
    )


def _request_language(request):
    """Requested ``?lang=``, else the request's language, else "de"."""
    lang = request.query_params.get("lang") or translation.get_language() or ""
    lang = lang.split("-")[0].lower()
    return lang if lang in LANGUAGES else "de"


class _PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_throttles(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [PublicReadThrottle()]
        return [PublicWriteThrottle()]


class PublicEventView(_PublicView):
    def get(self, request, slug):
        event = _public_events().filter(slug=slug).first()
        if event is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        with translation.override(_request_language(request)):
            return Response(public_event(event))


class CodeView(_PublicView):
    def get(self, request, code):
        try:
            invite = codes.lookup(code, timezone.now())
        except codes.CodeError as exc:
            return Response({"code": f"code_{exc.reason}"}, status=http.HTTP_404_NOT_FOUND)
        event = _public_events().filter(pk=invite.quota.event_id).first()
        if event is None:
            return Response({"code": "code_unknown"}, status=http.HTTP_404_NOT_FOUND)
        return Response({"event_slug": event.slug, "quota_name": invite.quota.name})


class RegisterView(_PublicView):
    def post(self, request, slug):
        event = _public_events().filter(slug=slug).first()
        if event is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        accepted = {
            "status": CONFIRMED,
            "email_verification_required": event.require_email_verification,
        }
        data = request.data if isinstance(request.data, dict) else {}
        if data.get("website"):
            # Honeypot filled: pretend success, store nothing.
            return Response(accepted, status=http.HTTP_201_CREATED)
        serializer = RegistrationInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"code": "invalid", "fields": serializer.errors},
                status=http.HTTP_400_BAD_REQUEST,
            )
        v = serializer.validated_data
        try:
            registration = services.register(
                event,
                name=v["name"],
                email=v["email"],
                companions=v["companions"],
                companion_names=v["companion_names"],
                answers=v["answers"],
                language=v.get("language") or _request_language(request),
                code=v["code"] or None,
            )
        except services.RegistrationError as exc:
            return error_response(exc)
        accepted["status"] = registration.status
        return Response(accepted, status=http.HTTP_201_CREATED)


def _registration(token):
    return (
        Registration.objects.select_related("event__venue", "event__organizer")
        .filter(token=token)
        .first()
    )


class _RegistrationView(_PublicView):
    def respond(self, request, registration):
        with translation.override(_request_language(request)):
            return Response(my_registration(registration))


class MyRegistrationView(_RegistrationView):
    def get(self, request, token):
        registration = _registration(token)
        if registration is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        return self.respond(request, registration)


class VerifyView(_RegistrationView):
    def post(self, request, token):
        registration = _registration(token)
        if registration is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        try:
            services.verify(registration)
        except services.RegistrationError as exc:
            return error_response(exc)
        return self.respond(request, _registration(token))


class CancelView(_RegistrationView):
    def post(self, request, token):
        registration = _registration(token)
        if registration is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        try:
            services.cancel(registration)
        except services.RegistrationError as exc:
            return error_response(exc)
        return self.respond(request, _registration(token))


class CalendarView(_PublicView):
    def get(self, request, token):
        registration = _registration(token)
        if registration is None or registration.status != CONFIRMED:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        with translation.override(registration.language):
            ics = build_ics(registration)
        response = HttpResponse(ics, content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{ICS_FILENAME}"'
        return response
