# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializers for follow-up questions ("Nachfragen"): input and list entries."""
from rest_framework import serializers

from manage.serializers.messages import AUDIENCES, audience_errors, dedupe_statuses
from manage.serializers.organizers import display_name


class InquiryInputSerializer(serializers.Serializer):
    audience = serializers.CharField()
    statuses = serializers.ListField(required=False, allow_null=True)
    ids = serializers.ListField(required=False, allow_null=True)

    def validate_audience(self, value):
        if value not in AUDIENCES:
            raise serializers.ValidationError("invalid", code="invalid")
        return value

    def validate(self, attrs):
        errors = audience_errors(attrs)
        if errors:
            raise serializers.ValidationError(
                {k: [serializers.ErrorDetail(c, code=c) for c in v] for k, v in errors.items()}
            )
        dedupe_statuses(attrs)
        return attrs


def inquiry_entry(inquiry, *, sent):
    return {
        "id": inquiry.pk,
        "created_at": inquiry.created_at,
        "author_name": display_name(inquiry.author) if inquiry.author else "",
        "audience": inquiry.audience,
        "statuses": list(inquiry.statuses),
        "recipient_count": inquiry.recipient_count,
        "sent_count": sent,
    }
