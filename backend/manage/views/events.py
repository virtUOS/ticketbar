# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Events, their quotas and registration questions.

Events the user cannot manage answer 404 everywhere; organizer-admin-only
actions (delete, lock, unlock) on a managed event answer 403.
"""
import copy

from django.db import transaction
from django.db.models import F, Max, Prefetch, Q
from rest_framework import status as http
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.response import Response

from accounts.roles import creatable_organizers, managed_events
from events.models import Event, EventDay, Question, QuestionTemplate, Quota
from manage.errors import ApiError, invalid
from manage.permissions import (
    check_event_admin,
    check_may_create_for,
    get_managed_event,
    get_visible_organizer,
    get_writable_event,
)
from manage.serializers.events import (
    EventCreateSerializer,
    EventSerializer,
    QuestionSerializer,
    QuotaSerializer,
)
from manage.views.base import ManageAPIView
from program.planning import placed_by_date
from registrations import services
from registrations.inquiries import answered_count
from registrations.models import Registration
from registrations.preview import make_preview_token
from registrations.queries import quota_usage

DAYS_IN_ORDER = Prefetch("days", queryset=EventDay.objects.order_by("date"))
QUOTAS_IN_ORDER = Prefetch("quotas", queryset=Quota.objects.order_by("position", "id"))


def _event_response(event, status=http.HTTP_200_OK):
    event = (
        Event.objects.select_related("organizer")
        .prefetch_related(QUOTAS_IN_ORDER, DAYS_IN_ORDER)
        .get(pk=event.pk)
    )
    context = {"usage": quota_usage([event.pk]), "placed": placed_by_date([event.pk])}
    return Response(EventSerializer(event, context=context).data, status=status)


def _validated(serializer_class, data, *, partial=False, instance=None, **context):
    serializer = serializer_class(instance, data=data, partial=partial, context=context)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


class EventListView(ManageAPIView):
    def get(self, request):
        events = managed_events(request.user)
        params = request.query_params
        if params.get("status"):
            events = events.filter(status=params["status"])
        if params.get("organizer"):
            events = events.filter(organizer__slug=params["organizer"])
        if params.get("q"):
            term = params["q"]
            events = events.filter(
                Q(title_de__icontains=term) | Q(title_en__icontains=term) | Q(slug__icontains=term)
            )
        events = list(
            events.select_related("organizer")
            .prefetch_related(QUOTAS_IN_ORDER, DAYS_IN_ORDER)
            .order_by(F("starts_at").asc(nulls_last=True), "pk")
        )
        ids = [e.pk for e in events]
        context = {"usage": quota_usage(ids), "placed": placed_by_date(ids)}
        return Response(EventSerializer(events, many=True, context=context).data)

    def post(self, request):
        slug = _validated(EventCreateSerializer, {"organizer": request.data.get("organizer")})
        organizer = get_visible_organizer(request.user, slug["organizer"])
        if not creatable_organizers(request.user).filter(pk=organizer.pk).exists():
            raise PermissionDenied
        data = _validated(EventSerializer, request.data, organizer=organizer)
        event = services.create_event(organizer, data, actor=request.user)
        return _event_response(event, http.HTTP_201_CREATED)


class EventDetailView(ManageAPIView):
    def get(self, request, pk):
        return _event_response(get_managed_event(request.user, pk))

    def patch(self, request, pk):
        event = get_writable_event(request.user, pk)
        data = _validated(EventSerializer, request.data, partial=True, instance=event, organizer=event.organizer)
        event = services.update_event(event, dict(data), actor=request.user)
        return _event_response(event)

    def delete(self, request, pk):
        event = get_managed_event(request.user, pk)
        check_event_admin(request.user, event)
        services.delete_event(
            event, actor=request.user, confirm_title=request.data.get("confirm_title")
        )
        return Response(status=http.HTTP_204_NO_CONTENT)


class EventPreviewTokenView(ManageAPIView):
    """Short-lived key for the public form preview; same access as reading."""

    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        return Response({"token": make_preview_token(event.pk)})


class EventStatusView(ManageAPIView):
    """POST ``publish``/``pause``/``resume``/``end``."""

    transition = None

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        event = services.change_event_status(event, self.transition, actor=request.user)
        return _event_response(event)


class EventCancelView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        services.cancel_event(event, actor=request.user)
        return _event_response(event)


class EventLockView(ManageAPIView):
    locked = True

    def post(self, request, pk):
        event = get_managed_event(request.user, pk)
        check_event_admin(request.user, event)
        event = services.set_admin_lock(event, self.locked, actor=request.user)
        return _event_response(event)


class EventCopyView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk, cancelled_ok=True)
        check_may_create_for(request.user, event)
        copy = services.copy_event(event, actor=request.user)
        return _event_response(copy, http.HTTP_201_CREATED)


# --- Quotas -------------------------------------------------------------------


def _quota_response(event, quotas, *, many=False, status=http.HTTP_200_OK):
    context = {"event": event, "usage": quota_usage([event.pk])}
    return Response(QuotaSerializer(quotas, many=many, context=context).data, status=status)


def _get_quota(event, qid):
    quota = Quota.objects.filter(event=event, pk=qid).first()
    if quota is None:
        raise NotFound
    return quota


class QuotaListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        return _quota_response(event, event.quotas.order_by("position", "id"), many=True)

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        data = _validated(QuotaSerializer, request.data, event=event)
        quota = services.create_quota(event, dict(data), actor=request.user)
        return _quota_response(event, quota, status=http.HTTP_201_CREATED)


class QuotaDetailView(ManageAPIView):
    def patch(self, request, pk, qid):
        event = get_writable_event(request.user, pk)
        quota = _get_quota(event, qid)
        data = _validated(
            QuotaSerializer, request.data, partial=True, instance=quota, event=event
        )
        quota = services.update_quota(quota, dict(data), actor=request.user)
        return _quota_response(event, quota)

    def delete(self, request, pk, qid):
        event = get_writable_event(request.user, pk)
        services.delete_quota(_get_quota(event, qid), actor=request.user)
        return Response(status=http.HTTP_204_NO_CONTENT)


# --- Questions ----------------------------------------------------------------


def _get_question(event, qid):
    question = Question.objects.filter(event=event, pk=qid).first()
    if question is None:
        raise NotFound
    return question


def _has_answers(event, question):
    return Registration.objects.filter(event=event, answers__has_key=str(question.pk)).exists()


def _save_question(question, data):
    for name, value in data.items():
        setattr(question, name, value)
    question.full_clean()
    with transaction.atomic():
        question.save()
    return question


def _apply_template(event, data):
    """New question at the end of ``event``, copied from an active template."""
    template_id = data["template"]
    template = None
    if set(data) == {"template"} and isinstance(template_id, int | str) and not isinstance(
        template_id, bool
    ):
        try:
            template = QuestionTemplate.objects.filter(pk=template_id, is_active=True).first()
        except (ValueError, TypeError):
            template = None
    if template is None:
        return invalid({"template": ["invalid"]})
    last = event.questions.aggregate(last=Max("position"))["last"]
    fields = {k: copy.deepcopy(v) for k, v in template.question_fields().items()}
    fields["position"] = 0 if last is None else last + 1
    question = _save_question(Question(event=event), fields)
    return Response(QuestionSerializer(question).data, status=http.HTTP_201_CREATED)


class QuestionListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        entries = []
        for question in event.questions.order_by("position", "id"):
            answered, base = answered_count(question)
            entries.append(
                {**QuestionSerializer(question).data, "answered": answered, "answer_base": base}
            )
        return Response(entries)

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        if "template" in request.data:
            return _apply_template(event, request.data)
        data = _validated(QuestionSerializer, request.data)
        # Allowed on published events too; later it becomes a follow-up question.
        question = _save_question(Question(event=event), data)
        return Response(QuestionSerializer(question).data, status=http.HTTP_201_CREATED)


class QuestionDetailView(ManageAPIView):
    def patch(self, request, pk, qid):
        event = get_writable_event(request.user, pk)
        question = _get_question(event, qid)
        data = _validated(QuestionSerializer, request.data, partial=True)
        if data.get("kind", question.kind) != question.kind and _has_answers(event, question):
            # Stored answers would no longer fit the new kind.
            raise ApiError("question_in_use", status=http.HTTP_409_CONFLICT)
        return Response(QuestionSerializer(_save_question(question, data)).data)

    def delete(self, request, pk, qid):
        event = get_writable_event(request.user, pk)
        question = _get_question(event, qid)
        if question.inquiries.exists():
            # The inquiry history references the question (PROTECT).
            raise ApiError("question_has_inquiries", status=http.HTTP_409_CONFLICT)
        # Stored answers keep the key; exports ignore unknown question ids.
        question.delete()
        return Response(status=http.HTTP_204_NO_CONTENT)
