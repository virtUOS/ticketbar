# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers for messages to participants (input validation and list entries)."""
from rest_framework import serializers

from manage.constants import BULK_MAX
from manage.serializers.events import TranslatedColumnsMixin
from manage.serializers.organizers import display_name
from registrations.messages import MESSAGE_STATUSES
from registrations.models import Message

AUDIENCES = (Message.Audience.STATUSES, Message.Audience.SELECTED)


def audience_errors(attrs):
    """Field errors for ``statuses``/``ids`` depending on ``audience`` (shared with inquiries)."""
    errors = {}
    if attrs["audience"] == Message.Audience.STATUSES:
        statuses = attrs.get("statuses")
        if (
            not isinstance(statuses, list)
            or not statuses
            or not all(s in MESSAGE_STATUSES for s in statuses)
        ):
            errors["statuses"] = ["invalid"]
    else:
        ids = attrs.get("ids")
        if (
            not isinstance(ids, list)
            or not 1 <= len(ids) <= BULK_MAX
            or not all(isinstance(i, int) and not isinstance(i, bool) for i in ids)
        ):
            errors["ids"] = ["invalid"]
    return errors


def dedupe_statuses(attrs):
    if attrs["audience"] == Message.Audience.STATUSES:
        attrs["statuses"] = list(dict.fromkeys(attrs["statuses"]))


class MessageInputSerializer(TranslatedColumnsMixin, serializers.Serializer):
    TRANSLATED = {"subject": 200, "body": 5000}
    audience = serializers.CharField()
    statuses = serializers.ListField(required=False, allow_null=True)
    ids = serializers.ListField(required=False, allow_null=True)

    def _no_line_breaks(self, value):
        # The subject becomes a mail header.
        if "\n" in value or "\r" in value:
            raise serializers.ValidationError("invalid", code="invalid")
        return value

    def validate_subject_de(self, value):
        return self._no_line_breaks(value)

    def validate_subject_en(self, value):
        return self._no_line_breaks(value)

    def validate_audience(self, value):
        if value not in AUDIENCES:
            raise serializers.ValidationError("invalid", code="invalid")
        return value

    def validate(self, attrs):
        errors = {}
        # English is all or nothing: a half-filled translation cannot be sent.
        if attrs.get("subject_en") and not attrs.get("body_en"):
            errors["body_en"] = ["required"]
        elif attrs.get("body_en") and not attrs.get("subject_en"):
            errors["subject_en"] = ["required"]
        errors.update(audience_errors(attrs))
        if errors:
            raise serializers.ValidationError(
                {k: [serializers.ErrorDetail(c, code=c) for c in v] for k, v in errors.items()}
            )
        dedupe_statuses(attrs)
        return attrs

    def texts(self):
        data = self.validated_data
        return {
            f"{field}_{lang}": data.get(f"{field}_{lang}", "")
            for field in ("subject", "body")
            for lang in ("de", "en")
        }


def message_entry(message, *, sent, open_count):
    return {
        "id": message.pk,
        "created_at": message.created_at,
        "subject_de": message.subject_de or "",
        "audience": message.audience,
        "statuses": list(message.statuses),
        "recipient_count": message.recipient_count,
        "sent_count": sent,
        "open_count": open_count,
        "author_name": display_name(message.author) if message.author else "",
    }
