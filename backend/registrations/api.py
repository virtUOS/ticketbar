# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Public, unauthenticated registration API.

No session authentication (hence no CSRF), throttled per hashed client IP.
GET requests never change state: verifying, cancelling and confirming attendance are POST-only, so
link scanners following mail links cannot trigger them.
"""
import math

from django.http import Http404, HttpResponse
from django.utils import timezone, translation
from rest_framework import exceptions
from rest_framework import status as http
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from common.throttling import PublicReadThrottle, PublicWriteThrottle
from events import codes
from events.models import Event
from mailing.ics import ICS_FILENAME, build_ics
from organizers.models import Organizer
from registrations import services
from registrations.directory import (
    _public_events,
    build_directory,
    folder_path,
    listed_events,
)
from registrations.engine.status import CONFIRMED, PENDING
from registrations.models import Registration
from registrations.preview import PreviewExpired, PreviewInvalid, read_preview_token
from registrations.serializers import (
    LANGUAGES,
    AnswerInputSerializer,
    RegistrationInputSerializer,
    error_codes,
    my_registration,
    public_event,
    public_event_list_item,
)

CONFLICT_CODES = {
    "already_registered",
    "closed",
    "no_open_quota",
    "full_closed",
    "not_confirmable",
    "not_answerable",
    "submissions_closed",
    "not_eligible",
    "submission_limit",
    "not_editable",
}
NOT_FOUND = {"code": "not_found"}


def error_response(exc):
    status = http.HTTP_409_CONFLICT if exc.code in CONFLICT_CODES else http.HTTP_400_BAD_REQUEST
    body = {"code": exc.code}
    if getattr(exc, "fields", None):
        body["fields"] = exc.fields
    return Response(body, status=status)


def _request_language(request):
    """Requested ``?lang=``, else the request's language, else "de"."""
    lang = request.query_params.get("lang") or translation.get_language() or ""
    lang = lang.split("-")[0].lower()
    return lang if lang in LANGUAGES else "de"


def public_exception_handler(exc, context):
    """Uniform ``{"code": ...}`` error bodies for the public views only."""
    response = exception_handler(exc, context)
    if response is None:
        return None
    if isinstance(exc, exceptions.Throttled):
        wait = exc.wait if exc.wait is not None else 1
        response.data = {"code": "throttled", "retry_after": max(1, math.ceil(wait))}
    elif isinstance(exc, exceptions.ParseError):
        response.data = {"code": "invalid_json"}
    elif isinstance(exc, (exceptions.NotFound, Http404)):
        response.data = dict(NOT_FOUND)
    return response


class _PublicView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_exception_handler(self):
        return public_exception_handler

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


class PublicPreviewView(_PublicView):
    """Public data of any event (also drafts) for a signed preview key."""

    def get(self, request, token):
        try:
            event_id = read_preview_token(token)
        except PreviewExpired:
            return Response({"code": "preview_expired"}, status=http.HTTP_404_NOT_FOUND)
        except PreviewInvalid:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        event = (
            Event.objects.select_related("venue", "organizer").filter(pk=event_id).first()
        )
        if event is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        with translation.override(_request_language(request)):
            response = Response({**public_event(event), "preview": True})
        response["Cache-Control"] = "no-store"
        return response


class DirectoryView(_PublicView):
    def get(self, request):
        return Response(build_directory(timezone.now()))


class OrganizerEventsView(_PublicView):
    LIMIT = 50

    def get(self, request, slug):
        organizer = (
            Organizer.objects.select_related("folder__parent__parent").filter(slug=slug).first()
        )
        if organizer is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        now = timezone.now()
        events = (
            listed_events(now)
            .prefetch_related("days")
            .filter(organizer=organizer)
            .order_by("starts_at", "id")[: self.LIMIT]
        )
        with translation.override(_request_language(request)):
            return Response(
                {
                    "organizer": {
                        "slug": organizer.slug,
                        "name": organizer.name,
                        "folders": folder_path(organizer),
                    },
                    "events": [public_event_list_item(e, now) for e in events],
                }
            )


class CodeView(_PublicView):
    def get(self, request, code):
        unknown = Response({"code": "code_unknown"}, status=http.HTTP_404_NOT_FOUND)
        try:
            invite = codes.find(code)
        except codes.CodeError:
            return unknown
        # Resolve the event first: a code of a non-public event reveals nothing.
        event = _public_events().filter(pk=invite.quota.event_id).first()
        if event is None:
            return unknown
        try:
            codes.check(invite, timezone.now())
        except codes.CodeError as exc:
            return Response({"code": f"code_{exc.reason}"}, status=http.HTTP_404_NOT_FOUND)
        now = timezone.now()
        with translation.override(_request_language(request)):
            return Response(
                {
                    "event_slug": event.slug,
                    "event_title": event.title,
                    "quota_name": invite.quota.name,
                    # Event level only: the public `state` ignores code quotas.
                    "registration_open": event.is_open_for_registration(now),
                }
            )


class RegisterView(_PublicView):
    def post(self, request, slug):
        event = _public_events().filter(slug=slug).first()
        if event is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        accepted = {
            "status": PENDING,
            "email_verification_required": event.require_email_verification,
        }
        data = request.data if isinstance(request.data, dict) else {}
        if data.get("website"):
            # Honeypot filled: pretend success, store nothing.
            return Response(accepted, status=http.HTTP_201_CREATED)
        serializer = RegistrationInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"code": "invalid", "fields": error_codes(serializer.errors)},
                status=http.HTTP_400_BAD_REQUEST,
            )
        v = serializer.validated_data
        try:
            registration = services.register(
                event,
                title=v["title"],
                first_name=v["first_name"],
                last_name=v["last_name"],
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


class AnswerView(_RegistrationView):
    def post(self, request, token):
        registration = _registration(token)
        if registration is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        serializer = AnswerInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response({"code": "invalid_answers"}, status=http.HTTP_400_BAD_REQUEST)
        v = serializer.validated_data
        try:
            services.answer_question(registration, v["question_id"], v["value"])
        except services.RegistrationError as exc:
            return error_response(exc)
        return self.respond(request, _registration(token))


class AttendView(_RegistrationView):
    def post(self, request, token):
        registration = _registration(token)
        if registration is None:
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        try:
            services.confirm_attendance(registration)
        except services.RegistrationError as exc:
            return error_response(exc)
        return self.respond(request, _registration(token))


class CalendarView(_PublicView):
    def get(self, request, token):
        registration = _registration(token)
        if (
            registration is None
            or registration.status != CONFIRMED
            or (
                registration.event.require_email_verification
                and registration.email_verified_at is None
            )
        ):
            return Response(NOT_FOUND, status=http.HTTP_404_NOT_FOUND)
        with translation.override(registration.language):
            ics = build_ics(registration)
        response = HttpResponse(ics, content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{ICS_FILENAME}"'
        return response
