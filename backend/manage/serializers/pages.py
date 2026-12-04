# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer for the info pages ("Hinweisseiten") of an event."""
import re

from rest_framework import serializers

from manage.serializers.events import TranslatedColumnsMixin
from program.models import RESERVED_PAGE_SLUGS, Page


class PageSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    TRANSLATED = {"title": 200, "body": None}
    REQUIRED = {"title_de"}  # the body may stay empty

    class Meta:
        model = Page
        fields = ["id", "slug", "position", "visibility", "is_published", "updated_at"]
        read_only_fields = ["id", "position", "updated_at"]
        # Uniqueness per event is checked by the view (409 ``page_slug_taken``).
        extra_kwargs = {"slug": {"validators": []}}

    def validate_slug(self, value):
        if not re.fullmatch(r"[-a-z0-9]+", value):
            raise serializers.ValidationError("Lowercase letters, digits and hyphens only.", code="invalid")
        if value in RESERVED_PAGE_SLUGS:
            raise serializers.ValidationError("This slug is reserved.", code="slug_reserved")
        return value
