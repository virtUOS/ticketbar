# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Serializer for the tracks of an event's program."""
from rest_framework import serializers

from manage.serializers.events import TranslatedColumnsMixin
from program.models import TRACK_COLORS, Item, Room, Track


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


class RoomSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    TRANSLATED = {"name": 200}
    REQUIRED = {"name_de"}

    class Meta:
        model = Room
        fields = ["id", "position"]
        read_only_fields = ["id", "position"]


class ItemWriteSerializer(TranslatedColumnsMixin, serializers.ModelSerializer):
    """Team-editable fields of an item; contributors are handled by the service."""

    TRANSLATED = {"title": 200, "abstract": 3000}
    REQUIRED = {"title_de"}

    kind = serializers.CharField(required=False)
    duration_minutes = serializers.IntegerField()
    track = serializers.IntegerField(required=False, allow_null=True)

    class Meta:
        model = Item
        fields = ["kind", "duration_minutes", "track", "internal_note"]

    def validate_kind(self, value):
        if value not in Item.Kind.values:
            raise serializers.ValidationError("Unknown kind.", code="invalid")
        return value

    def validate_duration_minutes(self, value):
        if not 1 <= value <= 600:
            raise serializers.ValidationError("Out of range.", code="invalid")
        return value

    def validate_track(self, value):
        if value is None:
            return None
        track = self.context["event"].tracks.filter(pk=value).first()
        if track is None:
            raise serializers.ValidationError("Unknown track.", code="invalid")
        return track


class ItemPatchSerializer(ItemWriteSerializer):
    """Titles may be blank individually; the view checks that one remains."""

    REQUIRED = set()


def item_entry(item):
    """Full item for the team, including the internal note."""
    reg = item.submitted_by
    return {
        "id": item.pk,
        "kind": item.kind,
        "status": item.status,
        "title_de": item.title_de or "",
        "title_en": item.title_en or "",
        "abstract_de": item.abstract_de or "",
        "abstract_en": item.abstract_en or "",
        "duration_minutes": item.duration_minutes,
        "track": item.track_id,
        "date": item.date.isoformat() if item.date else None,
        "start_time": item.start_time.strftime("%H:%M") if item.start_time else None,
        "room": item.room_id,
        "plenary": item.plenary,
        "version": item.version,
        "internal_note": item.internal_note,
        "contributors": [
            {
                "id": c.pk,
                "name": c.name,
                "affiliation": c.affiliation,
                "registration": c.registration_id,
            }
            for c in item.contributors.all()
        ],
        "submitted_by": None
        if reg is None
        else {"id": reg.pk, "name": reg.name, "email": reg.email, "status": reg.status},
        "consent_at": item.consent_at,
        "decided_at": item.decided_at,
        "decision_notified_at": item.decision_notified_at,
        "created_at": item.created_at,
    }
