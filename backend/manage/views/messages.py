# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Messages to participants: history, detail and sending (never edited or deleted)."""
from rest_framework import status as http
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from mailing.models import SentMail
from manage.errors import ApiError
from manage.permissions import get_managed_event, get_writable_event
from manage.serializers.messages import MessageInputSerializer, message_entry
from manage.views.base import ManageAPIView
from registrations.engine.status import ACTIVE
from registrations.messages import MESSAGE_STATUSES, eligible_registrations, message_stats
from registrations.messages import send_message as deliver
from registrations.models import Message, Registration, TimelineEntry
from registrations.services import RegistrationError


def _messages(event):
    return Message.objects.filter(event=event).select_related("author")


class MessageListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        counts = {s: 0 for s in MESSAGE_STATUSES}
        for r in eligible_registrations(event).values_list("status", flat=True):
            counts[r] += 1
        messages = list(_messages(event))
        stats = message_stats(m.pk for m in messages)
        return Response(
            {
                "counts": counts,
                "messages": [
                    message_entry(m, sent=stats[m.pk][0], open_count=stats[m.pk][1])
                    for m in messages
                ],
            }
        )

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        serializer = MessageInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            message, skipped = deliver(
                event,
                author=request.user,
                texts=serializer.texts(),
                audience=data["audience"],
                statuses=data.get("statuses"),
                ids=data.get("ids"),
            )
        except RegistrationError as exc:
            if exc.code == "no_recipients":
                raise ApiError("no_recipients", status=http.HTTP_409_CONFLICT) from exc
            raise
        return Response(
            {"message": message_entry(message, sent=0, open_count=message.recipient_count), "skipped": skipped},
            status=http.HTTP_201_CREATED,
        )


class MessageDetailView(ManageAPIView):
    def get(self, request, pk, mid):
        event = get_managed_event(request.user, pk)
        message = _messages(event).filter(pk=mid).first()
        if message is None:
            raise NotFound
        entries = {
            e.registration_id: e
            for e in TimelineEntry.objects.filter(
                kind=TimelineEntry.Kind.MESSAGE, data__message_id=message.pk
            )
        }
        mailed = set(
            SentMail.objects.filter(
                key__in=[f"tl:{e.pk}" for e in entries.values()], sent_at__isnull=False
            ).values_list("key", flat=True)
        )
        registrations = Registration.objects.filter(pk__in=entries).order_by("name", "id")
        def delivery(r):
            if f"tl:{entries[r.pk].pk}" in mailed:
                return "mailed"
            return "pending" if r.status in ACTIVE else "not_sent"

        recipients = [
            {
                "registration_id": r.pk,
                "name": r.name,
                "status": r.status,
                "delivery": delivery(r),
            }
            for r in registrations
        ]
        entry = message_entry(
            message,
            sent=sum(1 for r in recipients if r["delivery"] == "mailed"),
            open_count=sum(1 for r in recipients if r["delivery"] == "pending"),
        )
        entry.update(
            subject_en=message.subject_en or "",
            body_de=message.body_de or "",
            body_en=message.body_en or "",
            recipients=recipients,
        )
        return Response(entry)
