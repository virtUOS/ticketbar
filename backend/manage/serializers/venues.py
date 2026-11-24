# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer for venues; translated fields as their per-language columns."""
from django.conf import settings
from rest_framework import serializers

from venues.models import Venue

TRANSLATED = {"name": 200, "directions": None, "accessibility": None}
# Content is authored in German first; the German name is mandatory.
REQUIRED_TRANSLATIONS = {"name_de"}


def _translation_field(column, max_length):
    required = column in REQUIRED_TRANSLATIONS
    kwargs = {"required": required, "allow_blank": not required, "allow_null": False}
    if max_length:
        kwargs["max_length"] = max_length
    return serializers.CharField(**kwargs)


TRANSLATION_COLUMNS = [
    f"{field}_{lang}" for field in TRANSLATED for lang in settings.MODELTRANSLATION_LANGUAGES
]


class VenueSerializer(serializers.ModelSerializer):
    organizer = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = Venue
        fields = [
            "id",
            "organizer",
            *TRANSLATION_COLUMNS,
            "street",
            "postal_code",
            "city",
            "room",
            "map_url",
            "is_active",
        ]

    def get_fields(self):
        fields = super().get_fields()
        for field, max_length in TRANSLATED.items():
            for lang in settings.MODELTRANSLATION_LANGUAGES:
                column = f"{field}_{lang}"
                fields[column] = _translation_field(column, max_length)
        return fields

    def to_representation(self, venue):
        data = super().to_representation(venue)
        for column in TRANSLATION_COLUMNS:
            if data.get(column) is None:
                data[column] = ""
        return data


class VenueOrganizerSerializer(serializers.Serializer):
    """The ``organizer`` slug of a venue list/create request."""

    organizer = serializers.SlugField()
