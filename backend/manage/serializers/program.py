# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer for the tracks of an event's program."""
from rest_framework import serializers

from manage.serializers.events import TranslatedColumnsMixin
from program.models import TRACK_COLORS, Track


class TrackSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    TRANSLATED = {"name": 200}
    REQUIRED = {"name_de"}

    # A plain field: ChoiceField would report ``invalid_choice``; the API says ``invalid``.
    color = serializers.CharField(required=False)

    class Meta:
        model = Track
        fields = ["id", "color", "position"]
        read_only_fields = ["id", "position"]

    def validate_color(self, value):
        if value not in TRACK_COLORS:
            raise serializers.ValidationError("Unknown colour.", code="invalid")
        return value
