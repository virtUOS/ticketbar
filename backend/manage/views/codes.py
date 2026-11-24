# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Invite codes of an event: list, generate, mail personal codes, withdraw."""
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework import serializers
from rest_framework import status as http
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from events import codes
from events.models import InviteCode, Quota
from mailing.invite_codes import code_url, send_invite_code
from manage.errors import ApiError
from manage.permissions import get_managed_event, get_writable_event
from manage.views.base import ManageAPIView


def _entry(invite):
    return {
        "id": invite.pk,
        "quota_id": invite.quota_id,
        "code": invite.code,
        "kind": invite.kind,
        "email": invite.email,
        "uses": invite.uses,
        "max_uses": invite.max_uses,
        "expires_at": invite.expires_at,
        "link": code_url(invite),
        "sent_at": invite.sent_at,
    }


def _event_codes(event):
    return InviteCode.objects.filter(quota__event=event).select_related("quota__event")


class CodeCreateSerializer(serializers.Serializer):
    quota_id = serializers.IntegerField()
    kind = serializers.ChoiceField(choices=InviteCode.Kind.values)
    count = serializers.IntegerField(min_value=1, max_value=codes.MAX_COUNT, default=1)
    max_uses = serializers.IntegerField(min_value=1, max_value=10000, default=1)
    emails = serializers.ListField(
        child=serializers.EmailField(), min_length=1, max_length=codes.MAX_COUNT, required=False
    )
    expires_at = serializers.DateTimeField(required=False, allow_null=True)

    def validate_expires_at(self, value):
        if value is not None and value <= timezone.now():
            raise serializers.ValidationError("must be in the future", code="past")
        return value


def _unique_emails(emails):
    seen = {}
    for email in emails:
        seen.setdefault(email.strip().lower(), None)
    return list(seen)


class CodeListView(ManageAPIView):
    def get(self, request, pk):
        event = get_managed_event(request.user, pk)
        qs = _event_codes(event)
        quota = request.query_params.get("quota")
        if quota not in (None, ""):
            try:
                qs = qs.filter(quota_id=int(quota))
            except ValueError:
                raise ValidationError({"quota": ["invalid"]}, code="invalid") from None
        qs = qs.order_by("quota__position", "quota_id", "created_at", "pk")
        return Response([_entry(c) for c in qs])

    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        serializer = CodeCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        quota = event.quotas.filter(pk=data["quota_id"]).first()
        if quota is None:
            raise NotFound
        if quota.access != Quota.Access.CODE:
            raise ApiError("quota_not_code")
        kind = data["kind"]
        expires_at = data.get("expires_at")
        with transaction.atomic():
            if kind == InviteCode.Kind.PERSONAL and "emails" in data:
                created = []
                for email in _unique_emails(data["emails"]):
                    created += codes.generate(
                        quota, kind=kind, email=email, expires_at=expires_at
                    )
            else:
                created = codes.generate(
                    quota,
                    kind=kind,
                    count=data["count"],
                    max_uses=data["max_uses"],
                    expires_at=expires_at,
                )
        return Response([_entry(c) for c in created], status=http.HTTP_201_CREATED)


class CodeSendView(ManageAPIView):
    def post(self, request, pk):
        event = get_writable_event(request.user, pk)
        ids = request.data.get("ids")
        resend = request.data.get("resend", False)
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= codes.MAX_COUNT
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
        ):
            raise ValidationError({"ids": ["invalid"]}, code="invalid")
        if not isinstance(resend, bool):
            raise ValidationError({"resend": ["invalid"]}, code="invalid")
        results = {}
        for cid in dict.fromkeys(ids):
            results[str(cid)] = self._send_one(event, request.user, cid, resend)
        return Response({"results": results})

    @staticmethod
    def _send_one(event, sender, cid, resend):
        with transaction.atomic():
            invite = (
                _event_codes(event)
                .select_for_update(of=("self",))
                .filter(pk=cid)
                .first()
            )
            if invite is None:
                return "not_found"
            if invite.kind != InviteCode.Kind.PERSONAL or not invite.email:
                return "no_email"
            if invite.expires_at is not None and invite.expires_at <= timezone.now():
                return "expired"
            if invite.sent_at is not None and not resend:
                return "already_sent"
            InviteCode.objects.filter(pk=invite.pk).update(
                sent_at=timezone.now(), sent_count=F("sent_count") + 1
            )
        # After commit; ``invite.sent_count`` is still the value before this
        # mail, which makes the mail key (``invite-code:<id>[:<n>]``).
        send_invite_code(invite, sender)
        return "sent"


class CodeDetailView(ManageAPIView):
    def delete(self, request, pk, cid):
        event = get_writable_event(request.user, pk)
        with transaction.atomic():
            invite = _event_codes(event).select_for_update(of=("self",)).filter(pk=cid).first()
            if invite is None:
                raise NotFound
            if invite.uses == 0:
                invite.delete()
                return Response(status=http.HTTP_204_NO_CONTENT)
            # Already redeemed: keep it for the registrations, just stop it.
            invite.expires_at = timezone.now()
            invite.save(update_fields=["expires_at"])
        return Response(_entry(invite))
