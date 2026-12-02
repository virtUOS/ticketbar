# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Follow-up questions ("Nachfragen") of an event question: history and sending."""
from rest_framework import status as http
from rest_framework.response import Response

from mailing.models import SentMail
from manage.errors import ApiError
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.inquiries import InquiryInputSerializer, inquiry_entry
from manage.views.base import ManageAPIView
from manage.views.events import _get_question
from registrations.inquiries import send_inquiry
from registrations.models import Inquiry, TimelineEntry
from registrations.services import RegistrationError


def inquiry_sent_counts(inquiry_ids):
    """``{inquiry_id: mails sent}`` in a constant number of queries."""
    inquiry_ids = list(inquiry_ids)
    counts = {pk: 0 for pk in inquiry_ids}
    rows = list(
        TimelineEntry.objects.filter(
            kind=TimelineEntry.Kind.INQUIRY, data__inquiry_id__in=inquiry_ids
        ).values_list("pk", "data__inquiry_id")
    )
    sent = set(
        SentMail.objects.filter(
            key__in=[f"tl:{pk}" for pk, _ in rows], sent_at__isnull=False
        ).values_list("key", flat=True)
    )
    for pk, inquiry_id in rows:
        if f"tl:{pk}" in sent and inquiry_id in counts:
            counts[inquiry_id] += 1
    return counts


def deliver_inquiry(event, question, user, **kwargs):
    """``send_inquiry`` with its domain errors mapped to API errors."""
    try:
        return send_inquiry(event, question, author=user, **kwargs)
    except RegistrationError as exc:
        if exc.code == "no_recipients":
            raise ApiError("no_recipients", status=http.HTTP_409_CONFLICT) from exc
        raise


class InquiryListView(ManageAPIView):
    def get(self, request, pk, qid):
        event = get_managed_event(request.user, pk)
        question = _get_question(event, qid)
        inquiries = list(
            Inquiry.objects.filter(question=question)
            .select_related("author")
            .order_by("-created_at", "-id")
        )
        sent = inquiry_sent_counts(i.pk for i in inquiries)
        return Response([inquiry_entry(i, sent=sent[i.pk]) for i in inquiries])

    def post(self, request, pk, qid):
        event = get_writable_event(request.user, pk)
        question = _get_question(event, qid)
        serializer = InquiryInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        inquiry, skipped = deliver_inquiry(
            event,
            question,
            request.user,
            audience=data["audience"],
            statuses=data.get("statuses"),
            ids=data.get("ids"),
        )
        return Response(
            {"inquiry": inquiry_entry(inquiry, sent=0), "skipped": skipped},
            status=http.HTTP_201_CREATED,
        )
