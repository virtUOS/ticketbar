# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer of the question library (templates copied into events)."""
from rest_framework import serializers

from events.models import QuestionTemplate
from manage.serializers.events import QUESTION_FIELDS, QuestionFieldsSerializer
from manage.serializers.organizers import display_name


class QuestionTemplateSerializer(QuestionFieldsSerializer):
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = QuestionTemplate
        fields = ["id", *QUESTION_FIELDS, "is_active", "updated_at", "updated_by_name"]
        read_only_fields = ["id", "updated_at"]

    def get_updated_by_name(self, template):
        return display_name(template.updated_by) if template.updated_by else ""
