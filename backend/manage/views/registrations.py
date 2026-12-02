# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Participants of an event: list, detail, decisions, notes, bulk actions, export.

Every status change goes through ``registrations.services`` (event lock,
timeline, mail); reads and the export need ``can_manage_event``, writes
additionally an unlocked, not cancelled event.
"""
from django.conf import settings
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status as http
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from common.pagination import StandardPagination
from events.models import Question
from manage import exports
from manage.constants import BULK_MAX
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.registrations import detail_entry, list_entry, timeline_entry
from manage.views.base import ManageAPIView
from manage.views.inquiries import deliver_inquiry
from registrations import services
from registrations.models import Message, Registration
from registrations.queries import waitlist_positions
from registrations.services import RegistrationError

EXPORT_DEFAULT_LANGUAGE = "de"
XLSX_MIMETYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _registrations(event):
    return Registration.objects.filter(event=event).select_related("quota", "event")


def _get_registration(event, rid):
    registration = _registrations(event).filter(pk=rid).first()
    if registration is None:
        raise NotFound
    return registration


def _detail(registration):
    registration = _registrations(registration.event).get(pk=registration.pk)
    questions = registration.event.questions.order_by("position", "id")
    return detail_entry(registration, questions, waitlist_positions([registration]))


def _accept(registration, actor):
    return services.decide_pending(registration, accept=True, actor=actor)


def _reject(registration, actor):
    return services.decide_pending(registration, accept=False, actor=actor)


def _cancel(registration, actor):
    return services.cancel(registration, by_participant=False, actor=actor)


def _offer(registration, actor):
    return services.promote_manually(registration, actor=actor)


def _confirm_attendance(registration, actor):
    return services.confirm_attendance(registration, actor=actor)


ACTIONS = {
    "accept": _accept,
    "reject": _reject,
    "cancel": _cancel,
    "offer": _offer,
    "confirm_attendance": _confirm_attendance,
}
BULK_ACTIONS = ("accept", "reject", "cancel", "inquiry")


class RegistrationListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        qs = _registrations(event)
        params = request.query_params
        status = params.get("status")
        if status:
            if status not in Registration.Status.values:
                raise ValidationError({"status": ["invalid"]}, code="invalid")
            qs = qs.filter(status=status)
        quota = params.get("quota")
        if quota:
            try:
                qs = qs.filter(quota_id=int(quota))
            except ValueError:
                raise ValidationError({"quota": ["invalid"]}, code="invalid") from None
        attendance = params.get("attendance")
        if attendance == "open":
            qs = qs.filter(
                status=Registration.Status.CONFIRMED,
                attendance_due_at__isnull=False,
                attendance_confirmed_at__isnull=True,
            )
        elif attendance == "confirmed":
            qs = qs.filter(
                status=Registration.Status.CONFIRMED,
                attendance_confirmed_at__isnull=False,
            )
        search = params.get("q", "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(email__icontains=search))
        paginator = StandardPagination()
        page = paginator.paginate_queryset(qs.order_by("created_at", "id"), request, view=self)
        positions = waitlist_positions(page)
        return paginator.get_paginated_response([list_entry(r, positions) for r in page])


class RegistrationDetailView(ManageAPIView):
    def get(self, request, pk, rid):
        event = get_managed_event(request.user, pk)
        return Response(_detail(_get_registration(event, rid)))


class RegistrationActionView(ManageAPIView):
    operation = None  # set by as_view(operation=...)

    def post(self, request, pk, rid):
        event = get_writable_event(request.user, pk)
        registration = _get_registration(event, rid)
        ACTIONS[self.operation](registration, request.user)
        return Response(_detail(registration))


class RegistrationNoteView(ManageAPIView):
    def post(self, request, pk, rid):
        # Notes stay possible after a cancellation (follow-ups); a lock still
        # makes the event read-only for the team.
        event = get_writable_event(request.user, pk, cancelled_ok=True)
        registration = _get_registration(event, rid)
        entry = services.add_note(registration, text=request.data.get("text"), actor=request.user)
        return Response(timeline_entry(entry), status=http.HTTP_201_CREATED)


def _bulk_inquiry(request, event, ids):
    """One inquiry for the selected registrations; answers ``{sent, skipped}``.

    A missing, malformed or foreign ``question_id`` is a 400 like any other
    invalid bulk input.
    """
    question_id = request.data.get("question_id")
    question = None
    if isinstance(question_id, int) and not isinstance(question_id, bool):
        question = Question.objects.filter(event=event, pk=question_id).first()
    if question is None:
        raise ValidationError({"question_id": ["invalid"]}, code="invalid")
    inquiry, skipped = deliver_inquiry(
        event, question, request.user, audience=Message.Audience.SELECTED, ids=ids
    )
    return Response({"sent": inquiry.recipient_count, "skipped": skipped})


class RegistrationBulkView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        action = request.data.get("action")
        ids = request.data.get("ids")
        if action not in BULK_ACTIONS:
            raise ValidationError({"action": ["invalid"]}, code="invalid")
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= BULK_MAX
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
        ):
            raise ValidationError({"ids": ["invalid"]}, code="invalid")
        if action == "inquiry":
            return _bulk_inquiry(request, event, ids)
        # Each id runs in its own service transaction; one failure does not
        # undo the others.
        results = {}
        for rid in dict.fromkeys(ids):
            registration = Registration.objects.filter(event=event, pk=rid).first()
            if registration is None:
                results[str(rid)] = "not_found"
                continue
            try:
                ACTIONS[action](registration, request.user)
            except RegistrationError as exc:
                results[str(rid)] = exc.code
            else:
                results[str(rid)] = "ok"
        return Response({"results": results})


def _export_language(request):
    languages = {code for code, _name in settings.LANGUAGES}
    for candidate in (request.query_params.get("lang"), getattr(request.user, "language", "")):
        if candidate in languages:
            return candidate
    return EXPORT_DEFAULT_LANGUAGE


class RegistrationExportView(ManageAPIView):
    fmt = None  # "csv" | "xlsx", set by as_view(fmt=...)

    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        header, rows = exports.rows(event, _export_language(request))
        if self.fmt == "csv":
            content, content_type = exports.to_csv(header, rows), "text/csv; charset=utf-8"
        else:
            content, content_type = exports.to_xlsx(header, rows), XLSX_MIMETYPE
        filename = f"{event.slug}-teilnehmende-{timezone.localdate().isoformat()}.{self.fmt}"
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
